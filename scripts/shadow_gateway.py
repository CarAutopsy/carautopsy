#!/usr/bin/env python3
"""Shadow gateway: reads the TRIDENT selector + sidecar, calls the pinned engine's /estimate-bev. Shadow only.

Every estimate is a USER_ASSUMPTION. Nothing here sets or implies verified status, orderability or exact identity.
Fail closed: any change to the master, selector or sidecar since the build (409), a selector row that is not current
(409), an engine that is down (503) or an engine answer that disagrees with the request (502) yields no figures.
"""
import argparse, collections, csv, hashlib, html, json, math, os, re, sqlite3, sys, threading, urllib.request, urllib.error
from datetime import date, datetime, timezone
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import build_canonical_index as exporter  # noqa: E402
import offer_selection as policy  # noqa: E402
import shadow_pack as pack  # noqa: E402

GROSS_LIST = {"uvp_gross", "uvp_incl_mwst", "oem_list_price_brutto_eur", "canonical_list_price"}
NUMERIC = ("gross_price_eur", "own_weight_kg", "maximum_mass_kg", "continuous_power_kw", "consumption_kwh_100km")
# Explicit scenario inputs from issue #344 comment 7645698419, NOT accepted catalogue values.
# Exact IDs only; DE is the same-input comparison, not a local quotation.
REFERENCE_PROFILES = {
    "tesla.model-3.highland.standard-rwd.bev": {"case":"FIRST-01","gross_price_eur":37970,"own_weight_kg":1772,"maximum_mass_kg":2189,"continuous_power_kw":88,"consumption_kwh_100km":12.2},
    "tesla.model-3.highland.long-range-rwd.bev": {"case":"FIRST-02","gross_price_eur":45970,"own_weight_kg":1747,"maximum_mass_kg":2149,"continuous_power_kw":90,"consumption_kwh_100km":13.6},
    "tesla.model-y.juniper.standard-rwd.bev": {"case":"FIRST-03","gross_price_eur":39990,"own_weight_kg":1906,"maximum_mass_kg":2416,"continuous_power_kw":114,"consumption_kwh_100km":13.1},
    "tesla.model-y.juniper.long-range-rwd.bev": {"case":"FIRST-04","gross_price_eur":49990,"own_weight_kg":1891,"maximum_mass_kg":2445,"continuous_power_kw":114,"consumption_kwh_100km":14.5},
}
# Opt-in car list source. The default stays the shadow pack, so nothing changes unless it is asked for.
SELECTOR_SOURCE_ENV = "CARAUTOPSY_SELECTOR_SOURCE"
MAX_BODY = 64 * 1024
MAX_REPORTS = 200
LOOPBACK = ("127.0.0.1", "::1", "localhost")
TCO_KEYS = ("total_5y_eur", "monthly_eur", "energy_5y_eur", "insurance_5y_eur", "maintenance_5y_eur", "tyres_5y_eur", "inspection_5y_eur",
            "motor_tax_horizon_eur", "nova_eur", "list_price_eur")
DISPLAY_KEYS = ("horizonMonths", "horizonKm", "operatingTotalEur", "completeTotalEur", "monthlyEur", "eurPerKm", "depreciationEur")


class Refused(Exception):
    def __init__(self, status, message, **extra):
        super().__init__(message); self.status, self.message, self.extra = status, message, extra


class Gateway:
    blocker_text = ("not in the shadow MASTER: the inventory states no drivetrain and MASTER requires one; "
                    "none was invented")

    def __init__(self, work: Path, engine_url: str, chronos_root: Path | None = None, expected_commit: str | None = None):
        self.work, self.engine_url, self.chronos_root = Path(work), engine_url.rstrip("/"), chronos_root
        if not expected_commit:
            raise SystemExit("a declared engine commit is mandatory: the gateway will not run against an unpinned engine")
        self.expected_commit = expected_commit  # the engine that answers must report exactly this commit
        self.master, self.selector = self.work / "shadow_master.sqlite3", self.work / "selector.sqlite3"
        self.manifest = json.loads((self.work / "manifest.json").read_text())
        self.side = json.loads((self.work / "sidecar.json").read_text())
        self.as_of = date.fromisoformat(self.side["as_of"])
        self.reports, self.lock = collections.OrderedDict(), threading.Lock()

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

    # Price tiers, best first. Every EUR observation in the ledger is offered to the customer, labelled with its basis and date, as an
    # unverified research reference; a weaker tier is used only when no stronger one exists. Nothing here is a quotation or availability.
    # Pilot mode (owner 2026-12-14): every gross list-price basis the ledger uses counts as a list price (shadow_pack.list_price_basis);
    # "ab"/starting-from prices form their own lower tier; promotions and dealer observations are never a list price.
    PRICE_TIERS = (("list", lambda b: (pack.list_price_basis(b) or "from_price") != "from_price", "gross list price"),
                   ("from", lambda b: pack.list_price_basis(b) == "from_price", "gross 'from' price (base version), not the exact trim price"),
                   ("observed", lambda b: b == "observed_gross", "observed gross price, not a list price"))
    HISTORICAL_BASES = {"historical_list_price"}

    # R-UI-020a: legacy XPeng model names -> (display name, model year of the generation they duplicate). Display only:
    # config_ids are untouched; listing() then hides the duplicate that carries less data.
    XPENG_DISPLAY = {"G6 (facelift)": ("G6", 2026), "G9 (new generation)": ("G9", 2026),
                     "G9 (previous edition)": ("G9", 2025), "G9 first generation (pre-facelift)": ("G9", 2025),
                     "L03 (D03V)": ("L03", 2026)}

    @staticmethod
    def newest_source(picked):
        """Owner rule (2026-12-12): competing values in one tier resolve to the observation from the newest source, i.e.
        the highest NEXUS issue number. An observation that names no issue (e.g. a catalogue import) ranks below every
        numbered one. Resolved only when the highest issue carries one value; otherwise (None, None) and the operator chooses."""
        def issue(o):
            raw = o.get("source_ids_json")
            try:  # malformed provenance must never take down /configs: it just names no issue
                ids = json.loads(raw) if isinstance(raw, str) else (raw or [])
            except ValueError:
                return None
            if not isinstance(ids, list):
                ids = [ids]
            nums = [int(m) for s in ids for m in re.findall(r"NEXUS #(\d+)", str(s))]
            return max(nums) if nums else None
        ranked = [(issue(o), o) for o in picked]
        if not any(n is not None for n, _ in ranked):
            return None, None
        top = max(n for n, _ in ranked if n is not None)
        vals = {o["price_value"] for n, o in ranked if n == top}
        return (vals.pop(), f"NEXUS #{top}") if len(vals) == 1 else (None, None)

    @staticmethod
    def price_refs(side, market):
        obs = [(i, o) for i, o in enumerate(side["observations"])
               if o["market"] == market and o["currency"] == "EUR"
               and isinstance(o.get("price_value"), (int, float)) and not isinstance(o["price_value"], bool)
               and math.isfinite(o["price_value"]) and o["price_value"] > 0]
        # Historical (used-market) prices are reference-only: never prefilled, never count toward "complete".
        # Owner rule 2026-12-13: a historical list price (ledger basis "historical_list_price", or kind "historical") is a
        # reference only, never a prefill.
        def is_hist(o):
            return o.get("kind") == "historical" or o.get("price_basis") in Gateway.HISTORICAL_BASES
        # The unified offer-selection policy decides whether an offer is disputed evidence: staged by the
        # B024-R2 attribution review, or covered by a quarantine notice that explicitly concerns the price
        # field. A quarantine on another field (or quarantine_count alone) never blocks the price.
        policy_cfg = {"quarantine_notices": side.get("quarantine_notices") or [],
                      "offer_attribution_review": side.get("offer_attribution_review") or []}
        excluded, prefill_obs = {}, []
        for i, o in obs:
            if is_hist(o):
                continue
            reason = policy.disputed_offer(i, policy_cfg, o)
            if reason:
                excluded[i] = reason
            else:
                prefill_obs.append((i, o))
        # Every observation stays visible as a reference, whatever its basis; none of them is a quotation or availability.
        references = [{"id": o.get("id"), "value": o["price_value"], "basis": o.get("price_basis"),
                       "date": o.get("price_date"), "vat_status": o.get("vat_status")} for _, o in obs]
        for tier, bases, label in Gateway.PRICE_TIERS:
            picked = [o for _, o in prefill_obs if bases(o["price_basis"])]
            values = sorted({o["price_value"] for o in picked})
            if not values:
                continue
            one = len(values) == 1
            chosen, newest = (values[0], None) if one else Gateway.newest_source(picked)
            when = sorted({o["price_date"] for o in picked if o["price_value"] == chosen and o["price_date"]})
            others = [v for v in values if v != chosen]
            if chosen is None:
                note = f"competing {label} values: the operator must choose one"
            else:
                note = (f"{label}, from the research ledger" + (f" ({newest}, the newest source)" if newest else "")
                        + (f", dated {when[-1]}" if when else ", undated") + "; unverified, not a quotation or availability"
                        + (f"; other ledger value{'s' if len(others) > 1 else ''}: {', '.join(f'{v:g}' for v in others)}" if others else ""))
            # R-INT-045: a bdp prefill carries the market its price came from (source_market), so the
            # web BDP badge can show "closest market" instead of implying an Austrian list price.
            smarket = next((o.get("source_market") for o in picked
                            if o["price_value"] == chosen and o.get("source_market")), None)
            return {"prefill": chosen, "ambiguous": chosen is None, "candidates": values, "tier": tier, "references": references,
                    "basis": sorted({o["price_basis"] for o in picked})[0], "date": when[-1] if when else None,
                    "source": newest, "source_market": smarket, "note": note}
        hist = sorted((o for _, o in obs if is_hist(o) and o.get("price_date")), key=lambda o: o["price_date"])
        if hist:
            last = hist[-1]
            note = (f"historical list price {last['price_value']:g} EUR from {last['price_date'][:7]}, not a current price: "
                    "enter today's price yourself")
        elif excluded and not prefill_obs:
            note = ("every current EUR price for this vehicle in this market is disputed evidence ("
                    + ", ".join(sorted(set(excluded.values()))) + "): not prefilled; enter the price yourself")
        else:
            note = "the ledger holds no EUR price observation for this vehicle in this market: enter the price yourself"
        return {"prefill": None, "ambiguous": False, "candidates": [], "tier": None, "basis": None, "date": None, "references": references,
                "source_market": None, "note": note}

    # Owner decision 2026-12-12: when the ledger has no Austrian statutory own weight but has a curb weight, prefill
    # own weight = curb weight - 75 kg (driver allowance), clearly labelled as derived and unverified; the user edits it if
    # wrong. Only the prefill is derived here: the ledger keeps at_own_weight_kg empty (test_f02 safeguard).
    DRIVER_ALLOWANCE_KG = 75
    OWN_WEIGHT_LABEL = "own weight (statutory)"
    # Same owner rule extended 2026-12-12 ("get it from somewhere, the user can edit it") to the other engine inputs.
    # Each factor is the median over the BEV rows of the ledger at 0db52aa that state both values (n in brackets):
    PAYLOAD_KG = 480               # gross vehicle weight minus curb weight (n=213, range 291-630)
    CONTINUOUS_SHARE = 0.5         # continuous / peak electric power (n=53, range 0.33-0.71)
    WLTP_LOSS_FACTOR = 1.16        # WLTP consumption / (battery / WLTP range) (n=81, range 0.83-1.25)
    UNVERIFIED = "unverified: edit it if wrong"

    @staticmethod
    def derived_inputs(side):
        """Prefill missing engine inputs from the car's own other figures, each labelled with how it was derived.
        The ledger view (side) is not changed, and nothing is taken from another car."""
        G = Gateway
        values, derived, absent = dict(side["values"]), {}, list(side["absent"])
        num = lambda k: values.get(k) if isinstance(values.get(k), (int, float)) and values.get(k) > 0 else None  # noqa: E731

        # Staged secondary prefill (precedence: stated > staged > derived). Never replaces a stated value.
        _staged = side.get("staged") or {}
        _label_map = {
            "at_own_weight_kg": "own weight (statutory)",
            "gross_vehicle_weight_kg": "maximum permissible mass",
            "electric_continuous_power_kw": "continuous power",
            "wltp_consumption_kwh_100km": "WLTP consumption",
        }
        for _sk, _sv in _staged.items():
            if _sk not in values:
                continue
            if num(_sk) is not None:
                continue
            _val = _sv.get("value") if isinstance(_sv, dict) else None
            if not isinstance(_val, (int, float)) or _val <= 0:
                continue
            values[_sk] = _val
            _src = (_sv.get("source_type") or "secondary").upper()
            _url = _sv.get("url") or ""
            derived[_sk] = f"secondary source ({_src}): {_url}; not the manufacturer or statutory value; unverified: edit it if wrong"
            _lab = _label_map.get(_sk)
            if _lab is not None:
                absent = [a for a in absent if a != _lab]

        def put(key, value, label, how):
            values[key] = value
            derived[key] = f"derived: {how}; {G.UNVERIFIED}"
            nonlocal absent
            absent = [a for a in absent if a != label]

        if num("curb_weight_kg") is None and num("gross_vehicle_weight_kg") and num("gross_vehicle_weight_kg") > G.PAYLOAD_KG + G.DRIVER_ALLOWANCE_KG:
            gvw = num("gross_vehicle_weight_kg")
            put("curb_weight_kg", round(gvw - G.PAYLOAD_KG), "curb weight",
                f"maximum permissible mass {gvw:g} kg minus a typical payload of {G.PAYLOAD_KG} kg")
        if num("gross_vehicle_weight_kg") is None and num("curb_weight_kg"):
            curb = num("curb_weight_kg")
            put("gross_vehicle_weight_kg", round(curb + G.PAYLOAD_KG), "maximum permissible mass",
                f"curb weight {curb:g} kg plus a typical payload of {G.PAYLOAD_KG} kg; not the type-approval value")
        if values.get("at_own_weight_kg") is None and num("curb_weight_kg") and num("curb_weight_kg") > G.DRIVER_ALLOWANCE_KG:
            curb = num("curb_weight_kg")
            put("at_own_weight_kg", round(curb - G.DRIVER_ALLOWANCE_KG), G.OWN_WEIGHT_LABEL,
                f"curb weight {curb:g} kg minus {G.DRIVER_ALLOWANCE_KG} kg; not the statutory value")
        if num("electric_continuous_power_kw") is None and num("electric_peak_power_kw"):
            peak = num("electric_peak_power_kw")
            put("electric_continuous_power_kw", round(peak * G.CONTINUOUS_SHARE), "continuous power",
                f"{G.CONTINUOUS_SHARE:.0%} of peak power {peak:g} kW (typical ratio); not the certificate value")
        battery = num("battery_usable_kwh") or num("battery_gross_kwh") or num("battery_unspecified_kwh")
        if num("wltp_consumption_kwh_100km") is None and battery and num("wltp_range_km"):
            rng = num("wltp_range_km")
            put("wltp_consumption_kwh_100km", round(battery / rng * 100 * G.WLTP_LOSS_FACTOR, 1), "WLTP consumption",
                f"battery {battery:g} kWh over WLTP range {rng:g} km, times {G.WLTP_LOSS_FACTOR} for charging losses")
        return values, derived, absent

    def view(self, side, rows):
        in_master = side["ca_id"] is not None
        values, derived, absent = self.derived_inputs(side)
        # R-UI-020a: display-only normalization for XPeng
        make = side["make"]
        model = side["model"]
        legacy = make == "XPeng" and model in self.XPENG_DISPLAY
        if make == "XPeng" and model:
            model, legacy_year = self.XPENG_DISPLAY.get(model, (model, None))
        else:
            legacy_year = None
        # Year from the generation label when the ledger states none (display only).
        my_from = side.get("model_year_from")
        gen = side.get("generation") or ""
        if my_from is None and make == "XPeng":
            m = re.search(r"(20[12]\d)", gen)
            my_from = int(m.group(1)) if m else legacy_year
        out = {"ca_id": side["ca_id"], "inventory_config_id": side["inventory_config_id"], "make": make, "model": model,
               "variant": side["variant"], "model_year": side["model_year"], "_legacy_name": legacy,
               "model_year_from": my_from, "model_year_to": side.get("model_year_to"), "drivetrain": side["drivetrain"], "generation": side.get("generation"), "values": values,
               "derived": derived,
               "reference_profile": REFERENCE_PROFILES.get(side["inventory_config_id"]),
               "absent": absent, "unaccepted_present": side["unaccepted_present"], "strict_absent": side["strict_absent"],
               "conflict_count": side["conflict_count"], "quarantine_count": side["quarantine_count"], "in_master": in_master, "markets": {},
                "market_status": side.get("market_status")}
        if not in_master:
            out["blocker"] = self.blocker_text
        for m in ("AT", "DE"):
            p = self.price_refs(side, m)
            out["markets"][m] = {"selector": rows.get(m), "price": p,
                                 "estimate_inputs_missing": (absent +([] if p["prefill"] else ["gross price: " + p["note"]])) if in_master else []}
        return out

    def listing(self):
        self.integrity()
        rows = self.selector_rows()
        items = [self.view(s, rows.get(ca, {})) for ca, s in self.side["configs"].items()]
        items += [self.view(s, {}) for s in self.side["omitted_no_drivetrain"]]
        # R-UI-020a: hide display duplicates (same normalized model + year + trim + drivetrain)
        def _key(i):
            return (i.get("make",""), i.get("model",""), i.get("model_year_from"),
                    (i.get("variant") or "").strip().lower(), (i.get("drivetrain") or "").upper())
        # A legacy-named row never replaces a canonical one: it shows only when no canonical row has the same key.
        # Among rows of the same kind, the one with a price, then more engine inputs, wins. The XPeng range extender
        # (EREV) stays out of the BEV selector (owner decision pending).
        def _score(i):
            price = i["markets"].get("AT", {}).get("price", {}).get("prefill")
            return (0 if i.get("_legacy_name") else 1, 1 if price is not None else 0,
                    sum(1 for v in (i.get("values") or {}).values() if v is not None))
        seen = {}
        for i in items:
            if i.get("make") == "XPeng" and "(EREV)" in (i.get("variant") or ""):
                continue
            if i.get("make") != "XPeng":  # R-UI-020a dedup is scoped to XPeng; other makes are listed as before
                seen[("_", i["inventory_config_id"])] = i
                continue
            k = _key(i)
            if k not in seen or _score(i) > _score(seen[k]):
                seen[k] = i
        items = list(seen.values())
        for i in items:
            i.pop("_legacy_name", None)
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
        if req.get("acknowledged_uncertain_inputs") is not True:
            raise Refused(422, "the operator must acknowledge that own weight, power and the other vehicle inputs are unverified assumptions",
                          label="USER_ASSUMPTION — no estimate was calculated")
        confirmed = {k for k in (req.get("confirmed_fields") or []) if k in NUMERIC}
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
        if not 1 <= scenario["years"] <= 20 or not 1 <= scenario["annual_km"] <= 200000:
            raise Refused(422, "ownership years must be 1-20 and annual km 1-200000")
        if fin["type"] == "loan":
            price_in = round(nums["gross_price_eur"] * 100)
            if not 1 <= fin["term_months"] <= 600 or not 0 <= fin["nominal_rate_bp"] <= 100000:
                raise Refused(422, "loan term must be 1-600 months and the rate 0-1000 %")
            if not 0 <= fin["down_payment_cents"] < price_in:
                raise Refused(422, "the down payment must be at least 0 and below the price: nothing would be financed; choose cash instead")
        cmp_ids = req.get("comparison_ca_ids")
        if cmp_ids is not None:
            if not isinstance(cmp_ids, list) or len(cmp_ids) > 3 or not all(isinstance(x, str) for x in cmp_ids):
                raise Refused(422, "comparison_ca_ids must be a list of at most 3 configuration ids")
            cmp_ids = list(dict.fromkeys(cmp_ids))
        identity = {"make": side["make"], "model": f"{side['model']} {side['variant'] or ''}".strip() + f" [{side['inventory_config_id']}]",
                    "ca_id": ca, "inventory_config_id": side["inventory_config_id"]}
        payload = {"country": market, **nums, **scenario, "identity": identity, "finance": fin}
        status, resp = self.call_engine("/estimate-bev", payload)
        _, health = self.call_engine("/health")
        pf = {"gross_price_eur": self.price_refs(side, market)["prefill"], "own_weight_kg": side["values"]["at_own_weight_kg"],
              "maximum_mass_kg": side["values"]["gross_vehicle_weight_kg"], "continuous_power_kw": side["values"]["electric_continuous_power_kw"],
              "consumption_kwh_100km": side["values"]["wltp_consumption_kwh_100km"]}
        def origin(k):  # never inferred from numeric equality alone: only a field the operator confirmed or typed counts as operator-entered
            if k in confirmed:
                return "operator-entered or operator-confirmed test assumption"
            if pf[k] is not None and float(pf[k]) == nums[k]:
                return "research inventory reference value, not operator-confirmed, unaccepted"
            return "operator-supplied, not marked as confirmed"
        origins = {k: origin(k) for k in NUMERIC}
        receipt = {"label": "USER_ASSUMPTION — NOT VERIFIED — ILLUSTRATIVE, NOT A BINDING QUOTATION", "ca_id": ca,
                   "inventory_config_id": side["inventory_config_id"], "inventory_sha256": self.side["inventory_sha256"],
                   "market": market, "request": payload,
                   "request_sha256": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(), "input_origins": origins,
                   "operator_acknowledged_uncertain_inputs": True, "statutory_evidence_accepted": [],
                   "selector_at_consumption": {k: row[k] for k in ("discovered", "inventory_mapped", "exact_identity", "commercial",
                                                                  "statutory_complete", "assumption_calculable", "verified_eligible")},
                   "engine": {"commit": health.get("engine_commit"), "version": health.get("engine_version"),
                              "country_pack_status": health.get("country_pack_status")}, "as_of": self.as_of.isoformat()}
        if status != 200:
            raise Refused(422 if status < 500 else 502, resp.get("error", "engine refused"), receipt=receipt, engine_status=status)
        failed = self.contract_failures(resp, health, market, nums, scenario, fin, reg, start)
        if failed:  # the engine did not calculate what was asked: show nothing rather than numbers that disagree
            raise Refused(502, "engine answer disagrees with the request; no figures shown: " + "; ".join(failed), receipt=receipt)
        tco, f = resp["tco"], resp["finance"]["display"]
        checks = [c for i, c in enumerate(self.CHECK_NAMES) if i != 6 or "electricity_tariff" in scenario]
        body = {"receipt": receipt,
                "tco": {k: tco[k] for k in ("total_5y_eur", "monthly_eur", "energy_5y_eur", "insurance_5y_eur", "maintenance_5y_eur", "tyres_5y_eur",
                                            "inspection_5y_eur", "motor_tax_horizon_eur", "nova_eur", "list_price_eur", "first_registration_date",
                                            "ownership_start", "country_pack", "contains_unsourced")},
                "finance": {k: f.get(k) for k in ("completeTotalEur", "monthlyEur", "eurPerKm", "operatingTotalEur", "operatingMonthlyEur", "operatingEurPerKm",
                                                  "depreciationEur", "horizonMonths", "horizonKm", "interestEur", "feesEur", "effectiveAprPct")},
                "consistency": [{"check": c, "ok": True} for c in checks]}
        fl = resp["finance"]["flows"]
        inst = [x["amount_cents"] for x in fl if x.get("kind") == "instalment"]
        down = [x["amount_cents"] for x in fl if x.get("kind") == "down_payment"]
        # downPaymentEur is the requested amount, verified equal to the dated flow; the engine omits a zero flow
        body["finance"].update({"acquisitionEur": tco["list_price_eur"], "residualEur": resp["finance"]["residual"]["value_cents"] / 100,
                                "residualPct": fin["residual_pct"], "financing": fin["type"], "instalmentEur": inst[0] / 100 if inst else None,
                                "downPaymentEur": fin["down_payment_cents"] / 100 if fin["type"] == "loan" else None, "instalmentCount": len(inst)})
        sett = [x["amount_cents"] for x in fl if x.get("kind") == "settlement"]
        for k in ("depreciationEur", "interestEur", "feesEur"):  # the engine omits a zero component: for the customer that is EUR 0, not unknown
            if body["finance"].get(k) is None:
                body["finance"][k] = 0.0
        body["finance"].update({"termMonths": fin.get("term_months"), "settlementEur": sett[0] / 100 if sett else 0.0,
                                "nominalRatePct": fin["nominal_rate_bp"] / 100 if fin["type"] == "loan" else None,
                                "cashShortfallEur": max(0, (sett[0] if sett else 0) - resp["finance"]["residual"]["value_cents"]) / 100,
                                "instalmentsPaidInPeriod": len(inst)})
        body["period"] = {"years": scenario["years"], "months": f["horizonMonths"], "km_total": f["horizonKm"], "annual_km": scenario["annual_km"]}
        if cmp_ids:
            body["comparison"] = [self.comparison_entry(x, ca, market, body, scenario, req.get("finance")) for x in cmp_ids]
        body["report_sha256"], body["receipt_sha256"] = self.render_report(body)
        return body

    CMP_MISSING_LABELS = {"gross_price_eur": "price", "own_weight_kg": "unladen weight", "maximum_mass_kg": "maximum permissible mass",
                          "continuous_power_kw": "continuous power", "consumption_kwh_100km": "WLTP consumption"}

    def comparison_entry(self, cmp_id, main_ca, market, main_body, scenario, fin_raw):
        """Compact figures for the A4 summary's comparison table: the same scenario for every vehicle, each vehicle's own
        research reference values as inputs, computed by the same pipeline with the same contract checks. Never raises:
        a vehicle that cannot be calculated is named with the reason instead of showing figures."""
        side = self.side["configs"].get(cmp_id)
        if side is None:
            return {"label": str(cmp_id), "error": "unknown or non-master configuration"}
        label = f"{side['make']} {side['model']} {side['variant'] or ''}".strip()
        if cmp_id == main_ca:
            f, t = main_body["finance"], main_body["tco"]
        else:
            values, _, _ = self.derived_inputs(side)
            inputs = {"gross_price_eur": self.price_refs(side, market)["prefill"], "own_weight_kg": values.get("at_own_weight_kg"),
                      "maximum_mass_kg": values.get("gross_vehicle_weight_kg"), "continuous_power_kw": values.get("electric_continuous_power_kw"),
                      "consumption_kwh_100km": values.get("wltp_consumption_kwh_100km")}
            missing = [self.CMP_MISSING_LABELS[k] for k, v in inputs.items() if v is None]
            if missing:
                return {"label": label, "error": "missing " + ", ".join(missing)}
            try:
                out = self.estimate({"ca_id": cmp_id, "market": market, "inputs": inputs, "acknowledged_uncertain_inputs": True,
                                     "scenario": dict(scenario), "finance": fin_raw})
            except Refused as e:
                return {"label": label, "error": e.message}
            f, t = out["finance"], out["tco"]
        return {"label": label, "financing": f["financing"], "interest": f["interestEur"], "nominalRatePct": f["nominalRatePct"],
                "monthly": f["monthlyEur"], "perKm": f["eurPerKm"], "total": f["completeTotalEur"], "purchase": f["acquisitionEur"],
                "residual": f["residualEur"], "depreciation": f["depreciationEur"], "electricity": t["energy_5y_eur"],
                "insurance": t["insurance_5y_eur"], "maintenance": t["maintenance_5y_eur"], "tyres": t["tyres_5y_eur"],
                "inspection": t["inspection_5y_eur"], "tax": t["motor_tax_horizon_eur"]}

    CHECK_NAMES = ("engine commit is the declared pin", "response complete, finite and for the requested market", "all assumptions echoed unchanged",
                   "registration date, ownership start and price identical in engine tco", "horizon months and km match years and annual km",
                   "finance operating total = tco total", "tariff applied (energy = km x consumption x tariff)",
                   "residual, depreciation and financing flows reconcile in cents with the request", "total = operating + depreciation + interest + fees; monthly and per-km totals follow")

    @staticmethod
    def expected_flows(fin, price_c, res_c, horizon):
        """Independent exact model of the cash flows the pinned engine documents (integer cents, half-even once, final instalment absorbs rounding,
        outstanding balance settled at the horizon, zero flows omitted). Returns (flows, schedule, interest_cents)."""
        flows = [(0, "cash_price" if fin["type"] == "cash" else "down_payment", price_c if fin["type"] == "cash" else fin["down_payment_cents"])]
        schedule, interest_total = [], 0
        if fin["type"] == "loan":
            term, principal = fin["term_months"], price_c - fin["down_payment_cents"]
            r = Fraction(fin["nominal_rate_bp"], 120000)
            pay = round(Fraction(principal, term)) if r == 0 else round(principal * r / (1 - (1 + r) ** -term))
            bal = principal
            for m in range(1, min(term, horizon) + 1):
                i = round(bal * r)
                prin = bal if m == term else min(pay - i, bal)
                bal -= prin
                interest_total += i
                flows.append((m, "instalment", i + prin))
                schedule.append((m, i + prin, i, prin, bal))
            if bal:
                flows.append((horizon, "settlement", bal))
        flows.append((horizon, "resale", -res_c))
        return sorted(f for f in flows if f[2]), schedule, interest_total

    def contract_failures(self, resp, health, market, nums, scenario, fin, reg, start):
        """Every statement the engine could silently get wrong. Returns the failed check names; empty means the answer may be shown.

        The engine omits zero flows and zero components and returns no display figure for an absent one; those are treated as exactly zero.
        It does not echo annual km, years, tariff or loan terms, so those are verified through their effects (horizon, energy cost, and an
        exact re-computation of the dated cash flows, the amortisation schedule and the settlement). Fees were not requested and must be zero."""
        bad = []
        fin_ok = lambda cond, name: bad.append(name) if not cond else None
        finite = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
        cents = lambda v: isinstance(v, int) and not isinstance(v, bool)
        fin_ok(health.get("engine_commit") == self.expected_commit, self.CHECK_NAMES[0])
        try:
            tco, f_all = resp["tco"], resp["finance"]
            f = f_all["display"]
            optional = {"depreciationEur", "interestEur", "feesEur", "opportunityCostEur"}  # None means an absent zero component
            complete = (all(finite(tco.get(k)) for k in TCO_KEYS) and all(finite(f.get(k)) for k in DISPLAY_KEYS + ("operatingMonthlyEur", "operatingEurPerKm") if k not in optional)
                        and all(f.get(k) is None or finite(f.get(k)) for k in optional)
                        and isinstance(tco.get("contains_unsourced"), bool)
                        and str(tco.get("country_pack", "")).split("@")[0] == market and isinstance(f_all.get("flows"), list)
                        and isinstance(f_all.get("residual"), dict) and isinstance(f_all.get("components"), dict) and isinstance(f_all.get("totals"), dict))
            fin_ok(complete, self.CHECK_NAMES[1])
            if not complete:
                return bad
            echo = resp.get("assumptions") or {}
            fin_ok(all(finite(echo.get(k)) and float(echo[k]) == nums[k] for k in NUMERIC) and echo.get("registration_date") == reg, self.CHECK_NAMES[2])
            fin_ok(tco["first_registration_date"] == reg and tco["scenario_registration_date"] == reg and tco["ownership_start"] == start
                   and float(tco["list_price_eur"]) == nums["gross_price_eur"], self.CHECK_NAMES[3])
            years, km = scenario["years"], scenario["annual_km"]
            months = years * 12
            fin_ok(f["horizonMonths"] == months and f["horizonKm"] == km * years, self.CHECK_NAMES[4])
            fin_ok(abs(f["operatingTotalEur"] - tco["total_5y_eur"]) < 0.01, self.CHECK_NAMES[5])
            if "electricity_tariff" in scenario:
                kwh = km * years * nums["consumption_kwh_100km"] / 100
                fin_ok(abs(tco["energy_5y_eur"] - kwh * scenario["electricity_tariff"]) < 1.0, self.CHECK_NAMES[6])
            price_c = round(nums["gross_price_eur"] * 100)
            residual_c = round(price_c * fin["residual_pct"] / 100)
            comp, flows, tot = f_all["components"], f_all["flows"], f_all["totals"]
            res = f_all["residual"].get("value_cents")
            shown_c = lambda k: 0 if f.get(k) is None else round(f[k] * 100)
            ok = cents(res) and abs(res - residual_c) <= 1 and 0 <= res <= price_c
            if not ok:
                fin_ok(False, self.CHECK_NAMES[7])
                return bad
            exp_flows, exp_sched, exp_interest = self.expected_flows(fin, price_c, res, months)
            got_flows = sorted((x.get("month"), x.get("kind"), x.get("amount_cents")) for x in flows if x.get("amount_cents") != 0)
            got_sched = [(x.get("month"), x.get("payment_cents"), x.get("interest_cents"), x.get("principal_cents"), x.get("balance_cents"))
                         for x in (f_all.get("schedule") or [])]
            exp_comp = {"operating": round(tco["total_5y_eur"] * 100), "depreciation": price_c - res, "interest": exp_interest}
            exp_comp = {k: v for k, v in exp_comp.items() if v}
            got_comp = {k: v for k, v in comp.items() if v}
            typed = (all(cents(x.get("amount_cents")) and cents(x.get("month")) for x in flows if isinstance(x, dict))
                     and all(isinstance(x, dict) and all(cents(x.get(k)) for k in ("month", "payment_cents", "interest_cents", "principal_cents", "balance_cents"))
                             for x in (f_all.get("schedule") or [])))  # a boolean or float must never stand in for an exact integer
            ok = (typed and all(cents(v) for v in comp.values()) and set(got_comp) == set(exp_comp)
                  and all(abs(got_comp[k] - exp_comp[k]) <= (1 if k == "operating" else 0) for k in exp_comp)  # operating is rounded once from euros
                  and got_flows == exp_flows and got_sched == exp_sched  # dated flows, instalments and schedule exact; no fee flow
                  and shown_c("depreciationEur") == comp.get("depreciation", 0) and shown_c("interestEur") == comp.get("interest", 0) and shown_c("feesEur") == 0)
            fin_ok(ok, self.CHECK_NAMES[7])
            operating = got_comp.get("operating", 0)
            economic = sum(got_comp.values())
            net = sum(x[2] for x in got_flows) + operating
            seven = sum(tco[k] for k in ("nova_eur", "motor_tax_horizon_eur", "energy_5y_eur", "maintenance_5y_eur", "insurance_5y_eur", "tyres_5y_eur", "inspection_5y_eur"))
            nonneg = (all(tco[k] >= 0 for k in ("nova_eur", "motor_tax_horizon_eur", "energy_5y_eur", "maintenance_5y_eur", "insurance_5y_eur", "tyres_5y_eur", "inspection_5y_eur"))
                      and all(v >= 0 for v in comp.values()))  # a negative cost is never a valid answer, even when the sums still agree
            fin_ok(nonneg and cents(tot.get("economic_cost_cents")) and cents(tot.get("cash_flow_cents")) and tot["economic_cost_cents"] == economic
                   and tot["cash_flow_cents"] == net == economic  # no opportunity cost was requested, so cash-flow and economic totals coincide
                   and abs(f["completeTotalEur"] * 100 - economic) <= 0.5 and abs(seven - tco["total_5y_eur"]) <= 0.04  # seven cost components, each rounded
                   and abs(f["monthlyEur"] - f["completeTotalEur"] / months) < 0.006 and abs(f["eurPerKm"] - f["completeTotalEur"] / f["horizonKm"]) < 0.006
                   and abs(f["operatingMonthlyEur"] - tco["total_5y_eur"] / months) < 0.006
                   and abs(f["operatingEurPerKm"] - tco["total_5y_eur"] / f["horizonKm"]) < 0.006
                   and abs(tco["monthly_eur"] - tco["total_5y_eur"] / months) < 0.011, self.CHECK_NAMES[8])
        except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError):
            bad.append("response is malformed")
        return bad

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

    def store(self, doc):
        sha = hashlib.sha256(doc.encode()).hexdigest()
        with self.lock:
            self.reports[sha] = doc
            while len(self.reports) > MAX_REPORTS:
                self.reports.popitem(last=False)
        return sha

    def render_report(self, b):
        """Returns (customer summary sha, technical receipt sha). Both come from the same engine response."""
        return self.render_summary(b), self.render_receipt(b)

    def render_summary(self, b):
        r, t, f, per = b["receipt"], b["tco"], b["finance"], b["period"]
        q, esc = r["request"], html.escape
        eur = lambda v: "n/a" if v is None else f"EUR {v:,.2f}"
        km = lambda v: "n/a" if v is None else f"EUR {v:.2f}"
        yrs, mo = per["years"], per["months"]
        ident = q["identity"]["model"].rsplit(" [", 1)[0]
        rows = lambda items: "".join(f"<tr><td>{esc(k)}</td><td class='n'>{esc(v)}</td></tr>" for k, v in items)
        rows3 = lambda items: "".join(f"<tr><td>{esc(k)}</td><td class='n'>{esc(v)}</td><td><small>{esc(o)}</small></td></tr>" for k, v, o in items)
        loan = f["financing"] == "loan"
        rp = f["residualPct"]
        created = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        scen = [("Market", r["market"]), ("First registration", q["registration_date"]), ("Ownership start", q["ownership_start"]),
                ("Ownership period", f"{yrs} years ({mo} months)"), ("Annual mileage", f"{per['annual_km']:,} km a year ({per['km_total']:,} km in total)"),
                ("Electricity tariff", f"EUR {q['electricity_tariff']:.4g}/kWh" if q.get("electricity_tariff") is not None else "engine default")]
        fin_rows = [("Financing", "Loan" if loan else "Cash purchase (no financing)")]
        if loan:
            fin_rows += [("Down payment", eur(f["downPaymentEur"])),
                         (f"Monthly loan instalment ({f['instalmentsPaidInPeriod']} paid in the {per['months']}-month ownership period; loan term {f['termMonths']} months)", eur(f["instalmentEur"])),
                         ]
            fin_rows += [("Nominal interest rate", f"{f['nominalRatePct']:.2f} % a year")]
            if (f.get("settlementEur") or 0) > 0:
                if (f.get("cashShortfallEur") or 0) > 0:
                    fin_rows += [("Loan balance still owed at the end of ownership", eur(f["settlementEur"])),
                                 ("Assumed sale proceeds", eur(f["residualEur"])),
                                 ("CASH SHORTFALL you would have to pay when you sell (balance exceeds the assumed sale proceeds)", eur(f["cashShortfallEur"]))]
                else:
                    fin_rows += [("Loan balance settled at the end of ownership, from the sale proceeds (repayment, not an extra cost)", eur(f["settlementEur"]))]
            fin_rows += [
                         ("Interest paid during the ownership period", eur(f["interestEur"])), ("Fees", eur(f["feesEur"] or 0))]
        ops = [(f"Electricity ({per['annual_km']:,} km a year at EUR {q['electricity_tariff']:.4g}/kWh)" if q.get("electricity_tariff") is not None else f"Electricity ({per['annual_km']:,} km a year, engine default tariff)", eur(t["energy_5y_eur"])), ("Insurance", eur(t["insurance_5y_eur"])), ("Maintenance", eur(t["maintenance_5y_eur"])),
               ("Tyres", eur(t["tyres_5y_eur"])), ("Inspection", eur(t["inspection_5y_eur"])), ("Motor-related tax", eur(t["motor_tax_horizon_eur"]))]
        specs = [("Purchase price assumed", eur(q["gross_price_eur"]), r["input_origins"]["gross_price_eur"]),
                 ("Unladen weight assumed", f"{q['own_weight_kg']:g} kg", r["input_origins"]["own_weight_kg"]),
                 ("Maximum permissible mass assumed", f"{q['maximum_mass_kg']:g} kg", r["input_origins"]["maximum_mass_kg"]),
                 ("Continuous motor power assumed", f"{q['continuous_power_kw']:g} kW", r["input_origins"]["continuous_power_kw"]),
                 ("WLTP consumption assumed", f"{q['consumption_kwh_100km']:g} kWh/100 km", r["input_origins"]["consumption_kwh_100km"])]
        # Comparison table: the same rows the web comparison panel shows, computed when the summary was created.
        cmps = b.get("comparison") or []
        cmp_html = ""
        if cmps:
            okc = [e for e in cmps if "error" not in e]
            cval = lambda e, k: e.get(k) if isinstance(e.get(k), (int, float)) else None
            def ccell(e, k):
                if "error" in e:
                    return "<td class='n'>&ndash;</td>"
                v = cval(e, k)
                best = min((x for x in (cval(o, k) for o in okc) if x is not None), default=None)
                cls = " b" if len(okc) > 1 and v is not None and best is not None and v == best else ""
                return f"<td class='n{cls}'>{esc((km if k == 'perKm' else eur)(v))}</td>"
            def fintext(e):
                if e["financing"] == "loan":
                    return f"Loan, interest {eur(e.get('interest'))}" + (f", nominal {e['nominalRatePct']:.2f} % a year" if e.get("nominalRatePct") is not None else "")
                return "Cash purchase, no interest or fees"
            cmetric = lambda e: next((v for v in (cval(e, "total"), cval(e, "monthly")) if v is not None), float("inf"))
            cheap = min(okc, key=cmetric, default=None)
            cheap = cheap if cheap is not None and cmetric(cheap) < float("inf") else None
            def dcell(e):
                if "error" in e or cheap is None:
                    return "<td class='n'>&ndash;</td>"
                if e is cheap:
                    return "<td class='n'>Cheapest</td>"
                parts = []
                for k, unit in (("monthly", " / month"), ("total", " total")):
                    v, c = cval(e, k), cval(cheap, k)
                    if v is not None and c is not None:
                        parts.append(f"{'+' if v - c >= 0 else ''}{eur(v - c)}{unit}")
                return f"<td class='n'>{' &middot; '.join(esc(p) for p in parts) if parts else '&ndash;'}</td>"
            crow = lambda label, k: f"<tr><td>{esc(label)}</td>" + "".join(ccell(e, k) for e in cmps) + "</tr>"
            head = "<tr><th></th>" + "".join(f"<th>{esc(e['label'])}" + (f"<br><small>{esc(e['error'])}</small>" if "error" in e else "") + "</th>" for e in cmps) + "</tr>"
            finrow = "<tr><td>Financing</td>" + "".join("<td class='n'>&ndash;</td>" if "error" in e else f"<td><small>{esc(fintext(e))}</small></td>" for e in cmps) + "</tr>"
            diffrow = "<tr><td>Difference from cheapest</td>" + "".join(dcell(e) for e in cmps) + "</tr>"
            cmp_html = (f"<h2>Comparison of {len(cmps)} vehicles</h2><p class='sub'>Calculated when this summary was created, with the same scenario for every vehicle; "
                        "the other vehicles use their own unverified research reference values as inputs. Bold: the cheapest in the row.</p>"
                        f"<table class='cmp'>{head}"
                        + crow("Economic cost per month", "monthly") + crow("Cost per kilometre", "perKm") + crow("Total economic cost", "total")
                        + crow("Purchase price", "purchase") + crow(f"Residual value after {yrs} years ({rp:g}% of the price)", "residual")
                        + crow("Depreciation (price minus residual value)", "depreciation") + finrow
                        + crow("Electricity", "electricity") + crow("Insurance", "insurance") + crow("Maintenance", "maintenance")
                        + crow("Tyres", "tyres") + crow("Inspection", "inspection") + crow("Motor-related tax", "tax")
                        + diffrow + "</table>")
        css = ("@page{size:A4;margin:12mm}*{box-sizing:border-box}body{font:9.5pt/1.3 system-ui,Segoe UI,sans-serif;color:#111;margin:0}h1{font-size:16pt;margin:0}h2{font-size:10.5pt;margin:8px 0 3px;border-bottom:1px solid #999}"
               "table{border-collapse:collapse;width:100%}td{padding:2px 4px;border-bottom:1px solid #ddd}td.n{text-align:right;white-space:nowrap}.sub{color:#444;margin:2px 0 6px}"
               ".kpi{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:6px 0}.kpi div{border:1.5px solid #222;padding:5px 8px;min-width:0}.kpi b{display:block;font-size:14pt}.warn{border:2px solid #b00;padding:5px 8px;font-weight:600;margin:6px 0}"
               ".cols{display:flex;gap:12px}.cols>div{flex:1}small{color:#444}.noprint{margin:0 0 6px}@media print{.noprint{display:none}}"
               ".cmp{font-size:7.6pt}.cmp th{font-size:7.6pt;text-align:left;padding:1px 3px;border-bottom:1px solid #999;overflow-wrap:break-word}.cmp td{padding:1px 3px}.cmp .b{font-weight:700}@media print{.cmp{font-size:7pt}}")
        body = (f"<p class='noprint'><button onclick='window.print()'>Print / save as PDF</button></p><h1>Ownership cost summary</h1>"
                f"<div class='sub'><b>{esc(q['identity']['make'])} {esc(ident)}</b> &middot; created {created} &middot; inventory ID {esc(r['inventory_config_id'])} &middot; MASTER ID {esc(str(r['ca_id']))} &middot; inventory data {esc(r['inventory_sha256'][:16])} (as of {esc(r['as_of'])})</div>"
                f"<div class='warn'>ILLUSTRATIVE ESTIMATE, NOT A QUOTATION. DEMONSTRATION &mdash; NOT QUALIFIED FOR COMMERCIAL USE. Vehicle data are the operator's unverified assumptions; no statutory value or availability is confirmed.</div>"
                f"<div class='kpi'><div>Total economic cost over {yrs} years<b>{eur(f['completeTotalEur'])}</b></div><div>Economic cost per month ({mo} months)<b>{eur(f['monthlyEur'])}</b></div><div>Cost per kilometre<b>{km(f['eurPerKm'])}</b></div></div>"
                f"<div class='cols'><div><h2>Acquisition and value</h2><table>{rows([('Purchase price', eur(f['acquisitionEur'])), (f'Residual value after {yrs} years ({rp:g}% of price)', eur(f['residualEur'])), ('Depreciation (price minus residual)', eur(f['depreciationEur']))])}</table>"
                f"<h2>Financing</h2><table>{rows(fin_rows)}</table></div>"
                f"<div><h2>Scenario (as requested)</h2><table>{rows(scen)}</table>"
                f"<h2>Operating costs over {yrs} years</h2><table>{rows(ops)}<tr><td><b>Total operating costs</b></td><td class='n'><b>{eur(f['operatingTotalEur'])}</b></td></tr></table>"
                f"<p class='sub'>Operating cost per month {eur(f['operatingMonthlyEur'])}; per km {km(f['operatingEurPerKm'])}.</p></div></div>"
                f"{cmp_html}"
                f"<h2>How the totals are built</h2><p class='sub'>Total economic cost = depreciation + operating costs + interest and fees. The monthly economic cost is that total spread over {mo} months. "
                f"{'It is not the loan instalment: the instalment repays the financed price, while depreciation is the loss of value. Early-repayment fees, loan insurance and any difference between the nominal and the effective rate are not modelled.' if loan else 'It is an economic average, not a payment schedule: a cash purchase has no monthly payment.'}</p>"
                f"<h2>Vehicle assumptions entered (unverified)</h2><table><tr><th></th><th></th><th><small>Source / status</small></th></tr>{rows3(specs)}</table>"
                f"<p class='sub'><small>Insurance, maintenance, tyres, inspection and tax are the calculation engine's draft {esc(t['country_pack'])} policy assumptions and are not sourced values."
                f"{' The country pack contains values without a documented source (UNSOURCED_DEFAULT).' if t.get('contains_unsourced') else ''} "
                f"Technical receipt (request hash {esc(r['request_sha256'][:16])}, engine {esc(str(r['engine']['version']))}) is issued separately.</small></p>")
        return self.store(f"<!doctype html><html><head><meta charset='utf-8'><title>Ownership cost summary</title><style>{css}</style></head><body>{body}</body></html>")

    def render_receipt(self, b):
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
        body = (f"<p class='noprint'><button onclick='window.print()'>Print / save as PDF</button></p><h1>Technical audit receipt — {html.escape(q['identity']['make'])} / {html.escape(q['identity']['model'])}</h1>"
                f"<p class='warn'>{html.escape(r['label'])}. Every input is an assumption. No statutory value, availability or identity is verified.</p>"
                f"<h2>Identity and scenario receipt</h2><table>{rows(receipt_rows)}</table>"
                f"<h2>Inputs and origin</h2><table>{rows(origin_rows)}</table>"
                f"<h2>Selector state at calculation</h2><table>{rows(r['selector_at_consumption'])}</table>"
                f"<h2>Result (engine)</h2><table>{rows(result_rows)}</table>"
                f"<h2>Consistency checks</h2><table>{rows({c['check']: 'OK' for c in b['consistency']})}</table>")
        doc = f"<!doctype html><html><head><meta charset='utf-8'><title>Technical audit receipt</title><style>{css}</style></head><body>{body}</body></html>"
        sha = hashlib.sha256(doc.encode()).hexdigest()
        doc = doc.replace("</body>", f"<p>Content SHA-256 (of this document before this line): {sha}</p></body>")
        with self.lock:
            self.reports[sha] = doc
            while len(self.reports) > MAX_REPORTS:
                self.reports.popitem(last=False)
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
                if int(self.headers.get("Content-Length", 0)) > MAX_BODY:
                    # Drain the oversized body before answering: closing with unread request
                    # bytes resets the connection on Windows and the client never sees the 413.
                    remaining = int(self.headers.get("Content-Length", 0))
                    while remaining > 0:
                        chunk = self.rfile.read(min(remaining, 65536))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                    return self._send(413, {"error": "request too large"})
                try:
                    req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                except ValueError:
                    return self._send(422, {"error": "request body must be JSON"})
                self._run(lambda: gw.estimate(req))

            def log_message(self, *a):
                pass
        return H

    def serve(self, port: int, host: str = "127.0.0.1", allow_non_local: bool = False):
        if host not in LOOPBACK and not allow_non_local:
            raise SystemExit(f"refusing to bind the shadow gateway to {host}: it serves unaccepted research data and is loopback-only")
        return ThreadingHTTPServer((host, port), self.handler())


def _number(text):
    """A CSV number or None. The CSV holds only text; nothing is guessed."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _day(text):
    """An ISO day for a stated month or day; None for anything else (no guessed days)."""
    text = str(text or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return text + "-01"
    return None


class RosettaGateway(Gateway):
    """The same gateway over the ROSETTA master files (opt-in, CARAUTOPSY_SELECTOR_SOURCE=rosetta).

    The list is read from data/master/rosetta_cars.csv; the disposable selector is built from
    data/master/carautopsy_master.sqlite3 with the same exporter and the same as-of date, so an
    estimate uses exactly the engine inputs a shadow estimate uses. One item per accepted row; a row
    the master refused (no stated drivetrain) is listed with a blocker. The shadow path is untouched.
    """

    DEFAULT_CSV = Path(__file__).resolve().parents[1] / "data" / "master" / "rosetta_cars.csv"
    DEFAULT_MASTER = Path(__file__).resolve().parents[1] / "data" / "master" / "carautopsy_master.sqlite3"
    blocker_text = ("not in the ROSETTA master: the inventory states no drivetrain and the master requires "
                    "one; none was invented")
    used_note = "Used / no longer sold new"

    def __init__(self, engine_url, *, csv_path=None, master=None, selector=None,
                 chronos_root: Path | None = None, expected_commit: str | None = None):
        if not expected_commit:
            raise SystemExit("a declared engine commit is mandatory: the gateway will not run against an unpinned engine")
        self.engine_url, self.chronos_root, self.expected_commit = engine_url.rstrip("/"), chronos_root, expected_commit
        self.csv_path = Path(csv_path or self.DEFAULT_CSV)
        self.master = Path(master or self.DEFAULT_MASTER)
        self.selector = Path(selector or self.master.with_name("rosetta_selector.sqlite3"))
        if not self.csv_path.is_file():
            raise SystemExit(f"the ROSETTA master list is missing: {self.csv_path}; run scripts/rosetta_master_load.py")
        if not self.master.is_file():
            raise SystemExit(f"the ROSETTA master database is missing: {self.master}; run scripts/rosetta_master_load.py")
        rows = list(csv.DictReader(self.csv_path.read_text(encoding="utf-8").splitlines()))
        days = [_day(row.get(f"{m}_price_date")) for row in rows for m in ("at", "de")]
        # The newest stated price day: a selector built earlier would hide the newest offers.
        self.as_of = date.fromisoformat(max([d for d in days if d] or ["2026-12-11"]))
        self.side = {"inventory_sha256": hashlib.sha256(self.csv_path.read_bytes()).hexdigest(),
                     "as_of": self.as_of.isoformat(), "configs": {}, "omitted_no_drivetrain": []}
        for row in rows:
            side = self._side(row)
            if side["ca_id"]:
                self.side["configs"][side["ca_id"]] = side
            else:
                self.side["omitted_no_drivetrain"].append(side)
        self._build_selector()
        self.digests = {"rosetta_cars_sha256": hashlib.sha256(self.csv_path.read_bytes()).hexdigest(),
                        "master_sha256": hashlib.sha256(self.master.read_bytes()).hexdigest(),
                        "selector_sha256": hashlib.sha256(self.selector.read_bytes()).hexdigest()}
        self.folded, self.reports, self.lock = {}, collections.OrderedDict(), threading.Lock()

    def _side(self, row):
        """The shadow sidecar shape, built from one CSV row only."""
        weight_basis = row.get("own_weight_basis") or "at_own_weight_kg"
        own = _number(row.get("own_weight_kg"))
        values = {key: None for key in (
            "at_own_weight_kg", "curb_weight_kg", "gross_vehicle_weight_kg", "electric_continuous_power_kw",
            "electric_peak_power_kw", "wltp_consumption_kwh_100km", "battery_usable_kwh", "wltp_range_km",
            "battery_gross_kwh", "battery_unspecified_kwh", "measured_consumption_kwh_100km")}
        values.update({"gross_vehicle_weight_kg": _number(row.get("max_mass_kg")),
                       "electric_continuous_power_kw": _number(row.get("continuous_power_kw")),
                       "electric_peak_power_kw": _number(row.get("peak_power_kw")),
                       "wltp_consumption_kwh_100km": _number(row.get("wltp_kwh_100km")),
                       "battery_usable_kwh": _number(row.get("battery_usable_kwh"))})
        if weight_basis in ("at_own_weight_kg", "curb_weight_kg"):
            values[weight_basis] = own
        # Owner decision 2026-12-14: a used-section price is a historical price with its stated
        # date; it stays visible as a reference but is never a current list price prefill.
        section = row.get("section") or "new"
        observations = []
        for market in ("AT", "DE"):
            price = _number(row.get(f"{market.lower()}_price_eur"))
            if price is None:
                continue
            source = row.get(f"{market.lower()}_price_source") or ""
            basis = row.get(f"{market.lower()}_price_basis") or ""
            # R-INT-045: a bdp price names its source market in the CSV label ("bdp DE" / "bdp IT").
            sm = re.search(r"\b(DE|IT)\b", row.get(f"{market.lower()}_price_label") or "") if basis == "bdp" else None
            observations.append({"id": f"rosetta:{market}:{row['ca_id']}", "market": market, "price_value": price,
                                 "currency": "EUR", "price_basis": basis,
                                 "price_date": row.get(f"{market.lower()}_price_date") or "", "vat_status": None,
                                 "kind": "historical" if section == "used" else "list_price_observation",
                                 "source_market": sm.group(1) if sm else None,
                                 "source_ids_json": json.dumps([source] if source else [])})
        missing = [pack.LABEL[c] for c in pack.ESTIMATE_INPUTS if values.get(c) is None]
        return {"ca_id": (row.get("ca_id") if row.get("drivetrain") else None),
                "inventory_config_id": row.get("config_id"), "make": row.get("make") or "", "model": row.get("model") or "",
                "variant": row.get("variant") or row.get("trim") or None,
                "model_year": int(row["model_year"]) if str(row.get("model_year", "")).isdigit() else None,
                "model_year_from": int(row["model_year_from"]) if str(row.get("model_year_from", "")).isdigit() else None,
                "model_year_to": int(row["model_year_to"]) if str(row.get("model_year_to", "")).isdigit() else None,
                "drivetrain": row.get("drivetrain") or None,
                "generation": row.get("generation") or None, "values": values, "absent": missing,
                "unaccepted_present": [pack.LABEL[c] for c in pack.ESTIMATE_INPUTS if values.get(c) is not None],
                "strict_absent": (["real-world consumption"] if values["measured_consumption_kwh_100km"] is None else []) + ["CO2"],
                "conflict_count": 0, "quarantine_count": 0, "conflicts": [], "observations": observations,
                "market_status": row.get("market_status") or None, "section": section, "staged": {}}

    def _build_selector(self):
        """The same disposable projection the shadow pack builds, from the ROSETTA master."""
        try:
            exporter.build_selector_index(self.master, self.selector, as_of=self.as_of, mode="internal",
                                          allow_internal=True, allow_local_only=True, chronos_root=self.chronos_root)
        except Exception as e:  # noqa: BLE001  a master that cannot be projected is not served
            raise SystemExit(f"cannot build the ROSETTA selector from {self.master}: {e}")

    def integrity(self):
        have = {"rosetta_cars_sha256": hashlib.sha256(self.csv_path.read_bytes()).hexdigest(),
                "master_sha256": hashlib.sha256(self.master.read_bytes()).hexdigest(),
                "selector_sha256": hashlib.sha256(self.selector.read_bytes()).hexdigest()}
        bad = [key for key, value in have.items() if value != self.digests[key]]
        if bad:
            raise Refused(409, "ROSETTA files changed since the gateway was built: " + ", ".join(bad)
                          + "; rebuild before use")

    def view(self, side, rows):
        """The shadow shape plus the ROSETTA section; a used item carries a visible note."""
        out = super().view(side, rows)
        out["section"] = side.get("section") or "new"
        if out["section"] == "used":
            out["note"] = self.used_note
        return out

    @staticmethod
    def _key(item):
        return (item.get("make", ""), item.get("model", ""), item.get("model_year_from"),
                (item.get("variant") or "").strip().lower(), (item.get("drivetrain") or "").upper(),
                item.get("section") or "new")

    def listing(self):
        self.integrity()
        rows = self.selector_rows()
        items = [self.view(side, rows.get(side["ca_id"], {})) for side in self.side["configs"].values()]
        items += [self.view(side, {}) for side in self.side["omitted_no_drivetrain"]]
        for item in items:
            item.pop("_legacy_name", None)
        # One item per car: two ledger rows can describe the same car (the same make, model, year, variant and drive).
        # Keep the one the master accepted, then one with a price, then more stated values; the other is recorded as folded.
        groups = {}
        for item in sorted(items, key=lambda i: i["inventory_config_id"]):
            groups.setdefault(self._key(item), []).append(item)
        self.folded = {}
        out = []
        for group in groups.values():
            def score(item):
                price = item["markets"]["AT"]["price"]["prefill"]
                return (bool(item.get("in_master")), price is not None,
                        sum(1 for v in (item.get("values") or {}).values() if v is not None))
            keep = max(group, key=score)
            out.append(keep)
            for item in group:
                if item is not keep:
                    self.folded[item["inventory_config_id"]] = keep["inventory_config_id"]
        return sorted(out, key=lambda i: (i["make"].lower(), i["inventory_config_id"]))

    def health(self):
        body = super().health()
        body["kind"] = "ROSETTA GATEWAY"
        return body


def gateway_for(work: Path, engine_url: str, chronos_root: Path | None = None,
                expected_commit: str | None = None, source: str | None = None):
    """The gateway for the requested car list source; the shadow pack unless rosetta is asked for."""
    choice = (source if source is not None else os.environ.get(SELECTOR_SOURCE_ENV) or "shadow").strip().lower()
    if choice == "shadow":
        return Gateway(work, engine_url, chronos_root, expected_commit)
    if choice == "rosetta":
        return RosettaGateway(engine_url, chronos_root=chronos_root, expected_commit=expected_commit)
    raise SystemExit(f"unknown selector source {choice!r}: use shadow or rosetta")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workspace", type=Path); ap.add_argument("engine_url"); ap.add_argument("port", type=int)
    ap.add_argument("--chronos-root", type=Path, default=None)
    ap.add_argument("--selector-source", choices=("shadow", "rosetta"), default=None)
    ap.add_argument("--expected-commit", required=True, help="the engine commit the responding service must report")
    a = ap.parse_args(argv)
    gateway_for(a.workspace, a.engine_url, a.chronos_root, a.expected_commit, a.selector_source).serve(a.port).serve_forever()


if __name__ == "__main__":
    main()
