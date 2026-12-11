#!/usr/bin/env python3
"""OPERATION TRIDENT / WO-1d: selector -> engine -> financial report, end to end (shadow only).

Nothing here is committed, published or imported into production. The driver
* copies the pinned CHRONOS tree to a throwaway directory and serves its engine there,
* builds a shadow master in a temporary directory,
* shows, per candidate, what the pinned gate says about verified use, and
* runs real HTTP calls (/scenario, /finance, /report, /estimate-bev).

Two labelled journeys exist and are never mixed:
  SYNTHETIC CONTROL  make ``test``, artifacts and receipts invented here, to prove that a verified
                     selector -> engine -> report path works. RECEIPTS PROPOSED, NOT ACCEPTED.
  USER_ASSUMPTION    real inventory values the user supplies explicitly; the engine says so in its output.

Usage:  trident_trial.py --chronos-root <#354 checkout at the pin> [--inventory data/inventory/carautopsy.db]
"""
from __future__ import annotations

import argparse
import contextlib
import json
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_canonical_index as exporter  # noqa: E402
import index_db  # noqa: E402
import index_evidence as evidence  # noqa: E402

AS_OF = date(2026, 12, 11)
SEVEN = (
    ("tesla.model-y.juniper.standard-rwd.my2025.bev", "AT", "verified attempt + USER_ASSUMPTION"),
    ("tesla.model-3.highland.long-range-rwd.my2024.bev", "DE", "USER_ASSUMPTION"),
    ("tesla.model-3.highland.standard-rwd.my2023.bev", "DE", "negative"),
    ("xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev", "AT", "control"),
    ("xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev", "AT", "control"),
    ("byd.seal.eu-2026.design-rwd-230-kw-82-5-kwh-lfp.my2026.bev", "AT", "negative control"),
    ("byd.sealion-7.eu-2026.comfort-rwd.my2026.bev", "AT", "negative control"),
)
STATUTORY = ("at_own_weight_kg", "gross_vehicle_weight_kg", "electric_continuous_power_kw", "wltp_consumption_kwh_100km")
BINDINGS = {"dimensions.own_weight_kg": ("1800", "at_statutory_eigengewicht_kg"),
            "dimensions.max_permissible_mass_kg": ("2300", "gvw"),
            "performance.electric_motor_continuous_power_w": ("100000", "homologated_30_min_w"),
            "energy.consumption_wh_km.real_world": ("170", "real_world"),
            "emissions.co2_wltp_gpkm": ("0", "wltp")}


# Explicit scenario assumptions, stated by the operator of the trial and echoed in the transcript.
REGISTRATION = {"first_registration_date": "2026-12-15", "ownership_start": "2026-12-15", "basis": "customer_assumption"}
FINANCE_ASSUMPTIONS = {"residual_pct": 50, "cash_price_cents": 4000000}


class Trial(RuntimeError):
    pass


def candidate_report(inventory: Path) -> list[dict]:
    """What the inventory holds for the seven candidates (read-only) and why each can or cannot be verified."""
    conn = sqlite3.connect(f"{Path(inventory).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        out = []
        for config_id, market, role in SEVEN:
            row = conn.execute("SELECT * FROM configurations WHERE config_id = ?", (config_id,)).fetchone()
            if row is None:
                raise Trial(f"candidate {config_id} is not in the inventory")
            conflicts = conn.execute("SELECT field_name, kept_value, conflicting_value FROM conflicts WHERE config_id = ?",
                                     (config_id,)).fetchall()
            offers = conn.execute("SELECT market, price_value, price_basis, price_date FROM market_observations"
                                  " WHERE config_id = ?", (config_id,)).fetchall()
            missing = [name for name in STATUTORY if row[name] is None]
            out.append({"config_id": config_id, "market": market, "role": role,
                        "values": {name: row[name] for name in STATUTORY},
                        "missing_for_user_assumption": missing,
                        "indicative_prices": [dict(o) for o in offers if o["market"] == market],
                        "conflicts": [dict(c) for c in conflicts],
                        "verified": "no: no accepted artifact-bound receipt exists (register has 0 accepted fields)"})
        return out
    finally:
        conn.close()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _call(port: int, path: str, payload: dict | None = None):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method="POST" if payload is not None else "GET",
                                     data=None if payload is None else json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


@contextlib.contextmanager
def engine(chronos_root: Path, records: list[dict], work: Path):
    """A throwaway copy of the pinned engine serving exactly ``records`` as its catalogue."""
    tree = work / "engine"
    shutil.copytree(chronos_root, tree, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
    # The service asks git for its commit; the copy gets an empty throwaway repository (the pin is recorded in the report).
    subprocess.run(["git", "init", "-q"], cwd=tree, check=True)
    subprocess.run(["git", "-c", "user.email=trial@example.test", "-c", "user.name=trial", "commit", "-q",
                    "--allow-empty", "-m", "throwaway"], cwd=tree, check=True)
    variants = tree / "catalog" / "variants"
    shutil.rmtree(variants)
    variants.mkdir(parents=True)
    for record in records:
        (variants / f"{record['variant_id']}.json").write_text(json.dumps(record, sort_keys=True), encoding="utf-8")
    port = _free_port()
    process = subprocess.Popen([sys.executable, str(tree / "apps" / "api" / "engine_service.py"), "--port", str(port)],
                               cwd=tree, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise Trial("engine exited: " + process.stderr.read().decode()[-400:])
            with contextlib.suppress(OSError, urllib.error.URLError):
                if _call(port, "/health")[0] == 200:
                    break
            time.sleep(0.2)
        else:
            raise Trial("engine did not start")
        yield port
    finally:
        process.terminate()
        process.wait(timeout=10)


def synthetic_control(chronos_root: Path, work: Path) -> dict:
    """SYNTHETIC CONTROL: a complete, artifact-bound, gate-verified vehicle through selector -> engine -> report."""
    gate = evidence.load_gate(chronos_root)
    art = work / "artifacts"
    (art / "synthetic").mkdir(parents=True)
    (art / "synthetic" / "control.txt").write_text("SYNTHETIC CONTROL - not a real source\n", encoding="utf-8")
    master = work / "shadow.sqlite3"
    index_db.migrate(master)
    ca_id = index_db.mint(master)
    conn = index_db.connect(master)
    try:
        conn.execute(
            "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, generation_slug,"
            " variant_slug, trim_label, powertrain, drivetrain, body_style, vehicle_class, prod_from, record_status)"
            " VALUES (?, 'test', 'test', 'Control', 'control', 'Gen1', 'gen1', 'rwd', 'rwd', 'bev', 'RWD', 'SUV', 'M1',"
            " '2025-01', 'engine_accepted')", (ca_id,))
        row = dict(conn.execute("SELECT * FROM vehicle_config WHERE ca_id = ?", (ca_id,)).fetchone())
        for name, column in (("make", "make"), ("make_slug", "make_slug"), ("model", "model"),
                             ("model_slug", "model_slug"), ("generation", "generation"),
                             ("generation_slug", "generation_slug"), ("variant_slug", "variant_slug"),
                             ("variant_name", "variant_slug"), ("trim", "trim_label"), ("body_style", "body_style"),
                             ("powertrain", "powertrain"), ("vehicle_class", "vehicle_class"),
                             ("drivetrain", "drivetrain")):
            conn.execute("INSERT INTO source_assertions (ca_id, field_name, value_text, status, confidence, source_url,"
                         " source_date, rights_status, source_licence, is_selected) VALUES (?,?,?,?,?,?,?,?,?,1)",
                         (ca_id, f"identity.{name}", row[column], "approximate", "estimated", "https://example.test",
                          "2026-12-11", "open", "CC0 1.0"))
        conn.execute("INSERT INTO market_offer (ca_id, market, currency, list_price_gross_minor, price_tier, valid_from,"
                     " valid_to, valid_from_basis, availability, source_url, source_licence, rights_status, tco_ready)"
                     " VALUES (?, 'AT', 'EUR', 4000000, 'approximate', '2026-01-01', '2026-12-31', 'stated',"
                     " 'orderable', 'https://example.test', 'CC0 1.0', 'open', 1)", (ca_id,))
        evidence.register_artifact(conn, art, "synthetic/control.txt", edition="synthetic-1", captured_utc="2026-12-11",
                                   rights_status="open", note="SYNTHETIC CONTROL")
        identity = evidence.identity_of(master, ca_id)
        entries = {}
        for number, (path, (value, basis)) in enumerate(BINDINGS.items()):
            entries |= evidence.bind_field(
                conn, gate, ca_id=ca_id, market="AT", field_path=path, value=exporter.FIELDS[path](float(value)),
                identity=identity, artifact_ref="synthetic/control.txt", locator=f"line {number + 1}",
                measurement_basis=basis, receipt_id=f"synthetic-{number}", rights_status="open", source_licence="CC0 1.0",
                source_url="https://example.test", source_date="2026-12-11")
        entries |= evidence.bind_field(
            conn, gate, ca_id=ca_id, market="AT", field_path="offers.0.list_price_minor", value=4000000,
            identity=identity, artifact_ref="synthetic/control.txt", locator="price", measurement_basis="list_price",
            receipt_id="synthetic-price", rights_status="open", source_licence="CC0 1.0", source_url="https://example.test",
            source_date="2026-12-11")
    finally:
        conn.close()
    out = work / "published"
    exporter.build_v21(master, out, mode="public", as_of=AS_OF)
    record = json.loads((exporter.index_publish.load(out) / "variants" / "AT" / f"{ca_id}.json").read_text())
    register = evidence.register_with(chronos_root / "data" / "research" / "RETRACTED_EVIDENCE_MANIFEST.json", entries,
                                      work / "register.json", synthetic_pad=True)
    findings = evidence.gate_findings(gate, record, "AT", register, art)
    result = {"label": "SYNTHETIC CONTROL - RECEIPTS PROPOSED, NOT ACCEPTED", "ca_id": ca_id, "gate_findings": findings,
              "register_padding": "retraction hash lists padded with synthetic digests in a throwaway copy"}
    selector = work / "selector.sqlite3"
    exporter.build_selector_index(master, selector, as_of=AS_OF, verified={(ca_id, "AT")} if not findings else None)
    sel = sqlite3.connect(selector)
    sel.row_factory = sqlite3.Row
    result["selector_row"] = dict(sel.execute("SELECT * FROM selector WHERE ca_id = ? AND market = 'AT'", (ca_id,)).fetchone())
    if findings:
        return result
    record["verification_status"] = "verified"
    # The pinned engine reads the register from its own tree; the throwaway copy gets the proposed one.
    with engine(chronos_root, [record], work) as port:
        tree = work / "engine"
        shutil.copy(register, tree / "data" / "research" / "RETRACTED_EVIDENCE_MANIFEST.json")
        shutil.copytree(art, tree / "data" / "sources", dirs_exist_ok=True)
        _call(port, "/reload", {})
        base = {"variant_id": ca_id, "country": "AT", "annual_km": 15000, "years": 4,
                "registration_context": REGISTRATION}
        steps = {}
        for name, path, payload in (("scenario", "/scenario", base),
                                    ("finance", "/finance", {**base, "type": "cash", "horizon_months": 48, **FINANCE_ASSUMPTIONS}),
                                    ("report", "/report", {**base, "variant_ids": [ca_id]}),
                                    ("km_20000", "/scenario", {**base, "annual_km": 20000}),
                                    ("tariff_0_40", "/scenario", {**base, "electricity_tariff": 0.40})):
            status, body = _call(port, path, payload)
            steps[name] = {"http": status, "body": body}
        result["engine"] = steps
    return result


def estimate_journey(chronos_root: Path, work: Path, candidate: dict, *, country: str, price_eur: float,
                     tariff: float | None = None) -> dict:
    """USER_ASSUMPTION journey for a real inventory candidate: every number below is stated by the caller."""
    values = candidate["values"]
    missing = [name for name in STATUTORY if values[name] is None]
    if missing:
        return {"config_id": candidate["config_id"], "http": None, "refused": f"inventory lacks {missing}"}
    payload = {"country": country, "gross_price_eur": price_eur, "own_weight_kg": values["at_own_weight_kg"],
               "maximum_mass_kg": values["gross_vehicle_weight_kg"],
               "continuous_power_kw": values["electric_continuous_power_kw"],
               "consumption_kwh_100km": values["wltp_consumption_kwh_100km"], "registration_date": "2026-12-15",
               "ownership_start": "2026-12-15", "annual_km": 15000, "years": 4,
               "identity": {"make": candidate["config_id"].split(".")[0], "model": candidate["config_id"]},
               "finance": {"type": "cash", "residual_pct": 50}}
    if tariff is not None:
        payload["electricity_tariff"] = tariff
    with engine(chronos_root, [], work / "estimate-engine") as port:
        status, body = _call(port, "/estimate-bev", payload)
    return {"config_id": candidate["config_id"], "label": "USER_ASSUMPTION", "http": status, "inputs": payload, "body": body}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chronos-root", required=True, type=Path)
    parser.add_argument("--inventory", type=Path, default=Path(__file__).resolve().parents[1] / "data/inventory/carautopsy.db")
    parser.add_argument("--out", type=Path, default=None, help="write the full JSON transcript here")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="trident-") as tmp:
        work = Path(tmp)
        candidates = candidate_report(args.inventory)
        report = {"as_of": AS_OF.isoformat(), "chronos_head": evidence.CHRONOS_HEAD, "candidates": candidates}
        (work / "control").mkdir()
        report["synthetic_control"] = synthetic_control(args.chronos_root, work / "control")
        journeys = []
        for number, candidate in enumerate(candidates):
            if candidate["role"] in ("verified attempt + USER_ASSUMPTION", "USER_ASSUMPTION") or "control" in candidate["role"]:
                prices = candidate["indicative_prices"]
                if not prices:
                    journeys.append({"config_id": candidate["config_id"], "refused": "no indicative price for the market"})
                    continue
                (work / f"j{number}").mkdir()
                journeys.append(estimate_journey(args.chronos_root, work / f"j{number}", candidate,
                                                 country=candidate["market"], price_eur=float(prices[0]["price_value"])))
        report["user_assumption_journeys"] = journeys
    text = json.dumps(report, indent=2, sort_keys=True, default=str)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
