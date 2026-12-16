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
import hashlib
import math
import os
import stat
import tarfile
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
    ("tesla.model-y.juniper.standard-rwd.bev", "AT", "verified attempt + USER_ASSUMPTION"),
    ("tesla.model-3.highland.long-range-rwd.bev", "DE", "USER_ASSUMPTION"),
    ("tesla.model-3.highland.standard-rwd.bev", "DE", "negative"),
    ("xpeng.g6.oct-2026-facelift.rwd-long-range.bev", "DE", "control"),
    ("xpeng.p7-plus.oct-2026.rwd-long-range.bev", "DE", "control"),
    ("byd.seal.eu-2026.design-rwd-230-kw-82-5-kwh-lfp.bev", "DE", "negative control"),
    ("byd.sealion-7.eu-2026.comfort-rwd.bev", "DE", "negative control"),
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
            offers = conn.execute("SELECT market, price_value, currency, price_basis, price_date FROM market_observations"
                                  " WHERE config_id = ?", (config_id,)).fetchall()
            missing = [name for name in STATUTORY if row[name] is None]
            out.append({"config_id": config_id, "market": market, "role": role,
                        "values": {name: row[name] for name in STATUTORY},
                        "missing_for_user_assumption": missing,
                        "indicative_prices": [dict(o) for o in offers if o["market"] == market],
                        "observations_all_markets": [dict(o) for o in offers],
                        "conflicts": [dict(c) for c in conflicts],
                        "verified": "no: no accepted artifact-bound receipt exists (register has 0 accepted fields)"})
        return out
    finally:
        conn.close()


def rmtree(path: Path) -> None:
    """Remove a tree even when read-only or briefly locked (Windows), without hiding a real failure."""
    def retry(func, target, error):
        os.chmod(target, stat.S_IWRITE)
        func(target)
    for attempt in range(5):
        try:
            shutil.rmtree(path, onexc=retry)
            return
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.5)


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


def _materialize_pin(chronos_root: Path, head: str, tree: Path) -> None:
    """Extract the declared commit itself into ``tree`` (never worktree bytes).

    A tracked file edited locally (even one hidden from ``git status`` such as via
    ``assume-unchanged``) therefore cannot reach the throwaway engine copy: what runs
    is byte-for-byte the pinned revision ``git archive`` emits.
    """
    tree.mkdir(parents=True, exist_ok=True)
    archive = subprocess.Popen(["git", "-C", str(chronos_root), "archive", head],
                               stdout=subprocess.PIPE, env=evidence.git_env())
    try:
        with tarfile.open(fileobj=archive.stdout, mode="r|") as tar:
            tar.extractall(tree, filter="data")
    finally:
        if archive.stdout is not None:
            archive.stdout.close()
    if archive.wait() != 0:
        raise Trial(f"could not materialize the pinned revision {head[:12]} from {chronos_root}")


@contextlib.contextmanager
def engine(chronos_root: Path, records: list[dict], work: Path):
    """A throwaway copy of the pinned engine serving exactly ``records`` as its catalogue.

    Refuses (HOLD) any tree that is not the clean declared pin, so a wrong checkout can never be mistaken for it.
    The copy is materialized from the declared commit, not copied from the worktree.
    """
    head = evidence.verify_pin(chronos_root)
    tree = work / "engine"
    _materialize_pin(Path(chronos_root), head, tree)
    if not (tree / "apps" / "api" / "engine_service.py").is_file():
        raise Trial("pinned tree has no engine service to run")
    # The service asks git for its commit: point it at the pin's own git dir, so it reports the real pinned head.
    git_dir = subprocess.run(["git", "-C", str(chronos_root), "rev-parse", "--absolute-git-dir"], capture_output=True,
                             text=True, check=True, env=evidence.git_env()).stdout.strip()
    # Sanitized base environment first (no inherited repository selectors), then only
    # the engine's intended Git overrides.
    env = evidence.git_env(GIT_DIR=git_dir, GIT_WORK_TREE=str(tree))  # read-only for the pin
    variants = tree / "catalog" / "variants"
    shutil.rmtree(variants)
    variants.mkdir(parents=True)
    for record in records:
        (variants / f"{record['variant_id']}.json").write_text(json.dumps(record, sort_keys=True), encoding="utf-8")
    port = _free_port()
    process = subprocess.Popen([sys.executable, str(tree / "apps" / "api" / "engine_service.py"), "--port", str(port)],
                               cwd=tree, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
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
        process.stderr.close()


def _synthetic_reviewed_mapping(master: Path, ca_id: str) -> None:
    """SYNTHETIC reviewed mapping (snapshot ref and exact identifier) so the control meets every earlier state."""
    conn = index_db.connect(master)
    try:
        sha = "5" * 64
        conn.execute("INSERT INTO research_snapshots (snapshot_sha256, label, reviewed_by) VALUES (?, ?, ?)",
                     (sha, "SYNTHETIC CONTROL snapshot", "synthetic-fixture"))
        conn.execute("INSERT INTO snapshot_refs (snapshot_sha256, config_id, row_sha256, mapping_status, ca_id)"
                     " VALUES (?, 'test.control', ?, 'accepted', ?)", (sha, "6" * 64, ca_id))
        conn.execute("INSERT INTO vehicle_identifiers (namespace, market, code, ca_id, source_edition, mapping_status)"
                     " VALUES ('AT_TYPE_CODE', 'AT', 'SYNTHETIC-1', ?, 'synthetic-1', 'accepted')", (ca_id,))
    finally:
        conn.close()


def synthetic_control(chronos_root: Path, work: Path) -> dict:
    """SYNTHETIC CONTROL: a complete, artifact-bound, gate-verified vehicle through selector -> engine -> report."""
    gate = evidence.load_gate(chronos_root)
    art = work / "artifacts"
    (art / "synthetic").mkdir(parents=True)
    (art / "synthetic" / "control.txt").write_text("SYNTHETIC CONTROL - not a real source\n", encoding="utf-8")
    master = work / "shadow.sqlite3"
    index_db.migrate(master)
    index_db.provision_issuer_authority(master, scope="isolated_test")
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
        evidence.register_artifact(conn, art, "synthetic/control.txt", edition="synthetic-1", captured_utc="2026-12-11", local_only=False,
                                   rights_status="open", note="SYNTHETIC CONTROL")
        identity = evidence.identity_of(master, ca_id)
        entries = {}
        for number, (path, (value, basis)) in enumerate(BINDINGS.items()):
            entries |= evidence.bind_field(
                conn, gate, ca_id=ca_id, market="AT", field_path=path, value=exporter.FIELDS[path](float(value)),
                identity=identity, artifact_ref="synthetic/control.txt", locator=f"line {number + 1}",
                measurement_basis=basis, receipt_id=f"synthetic-{number}", source_licence="CC0 1.0",
                source_url="https://example.test", source_date="2026-12-11")
        entries |= evidence.bind_field(
            conn, gate, ca_id=ca_id, market="AT", field_path="offers.0.list_price_minor", value=4000000,
            identity=identity, artifact_ref="synthetic/control.txt", locator="price", measurement_basis="list_price",
            receipt_id="synthetic-price", source_licence="CC0 1.0", source_url="https://example.test",
            source_date="2026-12-11")
    finally:
        conn.close()
    _synthetic_reviewed_mapping(master, ca_id)
    out = work / "published"
    exporter.build_v21(master, out, mode="public", as_of=AS_OF)
    register = evidence.register_with(chronos_root / "data" / "research" / "RETRACTED_EVIDENCE_MANIFEST.json", entries,
                                      work / "register.json", synthetic_pad=True)
    verdict = evidence.issue_verdict(gate, master, ca_id, "AT", chronos_root=chronos_root, register_path=register,
                                     artifact_root=art, as_of=AS_OF)
    findings = verdict["findings"]
    result = {"label": "SYNTHETIC CONTROL - RECEIPTS PROPOSED, NOT ACCEPTED", "ca_id": ca_id, "gate_findings": findings,
              "register_padding": "retraction hash lists padded with synthetic digests in a throwaway copy"}
    selector = work / "selector.sqlite3"
    exporter.build_synthetic_selector_index(master, selector, as_of=AS_OF, chronos_root=chronos_root,
                                            register_path=register, artifact_root=art)
    sel = sqlite3.connect(selector)
    try:
        sel.row_factory = sqlite3.Row
        result["selector_row"] = dict(sel.execute("SELECT * FROM selector WHERE ca_id = ? AND market = 'AT'", (ca_id,)).fetchone())
        result["projection"] = sel.execute("SELECT kind FROM projection").fetchone()[0]
        result["synthetic_gate_passed"] = sel.execute(
            "SELECT passed FROM synthetic_gate_result WHERE ca_id = ? AND market = 'AT'", (ca_id,)).fetchone()[0]
    finally:
        sel.close()
    if findings or not result["synthetic_gate_passed"]:
        return result
    # Handoff: the engine is given the record the SELECTOR ROW points at (its ca_id and market), read from the
    # published generation. Nothing is rebuilt or copied by hand except the single labelled verification flag.
    row = result["selector_row"]
    published = exporter.index_publish.load(out) / "variants" / row["market"] / f"{row['ca_id']}.json"
    record = json.loads(published.read_text())
    published_digest = exporter.record_digest(record)
    result["handoff"] = {"selector_ca_id": row["ca_id"], "record_file": published.relative_to(out).as_posix(),
                         "record_sha256_matches_verdict": published_digest == verdict["record_sha256"],
                         "published_record_sha256": published_digest,
                         "record_price_minor": record["offers"][0]["list_price_minor"],
                         "selector_price_minor": row["price_minor"]}
    record["verification_status"] = "verified"
    # The verdict covers the published record; the engine receives that record plus
    # exactly this one labelled flag. Record both digests so the distinction is explicit.
    result["handoff"]["engine_record_sha256"] = exporter.record_digest(record)
    result["handoff"]["engine_record_matches_published_except_status"] = (
        exporter.record_digest({k: v for k, v in record.items() if k != "verification_status"}) == published_digest)
    result["handoff"]["verdict_covers"] = "published record only (before verification_status is added for the engine)"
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
    result["checks"] = validate_control(result)
    return result


MANDATORY_CHECKS = (
    "all_http_200",
    "engine_used_the_selector_record",
    "record_matches_verdict",
    "engine_record_is_published_plus_verification_status",
    "price_selector_equals_record",
    "finance_depreciation_is_price_minus_resale",
    "finance_operating_equals_scenario_total",
    "more_km_costs_more",
    "dearer_electricity_costs_more",
    "report_is_conditional_not_verified",
)


def validate_control(result: dict) -> dict:
    """Product-level checks on the control's engine output; a 200 alone proves nothing.

    HTTP statuses are judged first: on any failure every check is recorded False (the
    failed steps and their bodies stay in the transcript) instead of raising KeyError
    while reading success-only fields.
    """
    steps, handoff = result["engine"], result["handoff"]
    if not all(step["http"] == 200 for step in steps.values()):
        return {name: False for name in MANDATORY_CHECKS}
    scenario = steps["scenario"]["body"]
    operating = steps["finance"]["body"]["finance"]["components"]["operating"]
    depreciation = steps["finance"]["body"]["finance"]["components"]["depreciation"]
    total = scenario["tco"]["total_5y_eur"]
    checks = {
        "all_http_200": True,
        "engine_used_the_selector_record": scenario["variant_id"] == handoff["selector_ca_id"],
        "record_matches_verdict": handoff["record_sha256_matches_verdict"],
        "engine_record_is_published_plus_verification_status":
            bool(handoff.get("engine_record_matches_published_except_status")),
        "price_selector_equals_record": handoff["record_price_minor"] == handoff["selector_price_minor"],
        "finance_depreciation_is_price_minus_resale": depreciation == handoff["selector_price_minor"] - round(
            handoff["selector_price_minor"] * FINANCE_ASSUMPTIONS["residual_pct"] / 100),
        "finance_operating_equals_scenario_total": operating == round(total * 100),
        "more_km_costs_more": steps["km_20000"]["body"]["tco"]["total_5y_eur"] > total,
        "dearer_electricity_costs_more": steps["tariff_0_40"]["body"]["tco"]["total_5y_eur"] > total,
        "report_is_conditional_not_verified": steps["report"]["body"]["mode"] == "CONDITIONAL_SCENARIO",
    }
    return checks


def control_failures(report: dict) -> list[str]:
    """Acceptance failures for the synthetic control: gate findings, or an incomplete/false check set."""
    control = report.get("synthetic_control") or {}
    failures = []
    checks = control.get("checks")
    if not isinstance(checks, dict) or set(checks) != set(MANDATORY_CHECKS):
        failures.append("control: incomplete engine checks")
    else:
        failures += [name for name, ok in checks.items() if not ok]
    if control.get("gate_findings"):
        failures.append("control: gate findings")
    return failures


LIST_PRICE_BASES = ("canonical_list_price", "uvp_gross", "uvp_incl_mwst", "oem_list_price_brutto_eur")  # gross, VAT-inclusive


def single_list_price(candidate: dict) -> tuple[float | None, str]:
    """The one gross list price for the candidate's market, or why there is none. Never picks the first row."""
    market = candidate["market"]
    found = [o for o in candidate["observations_all_markets"] if o["market"] == market]
    if not found:
        return None, f"inventory holds no {market} price observation (it holds: {sorted({o['market'] for o in candidate['observations_all_markets']}) or 'none'})"
    listed = [o for o in found if o["price_basis"] in LIST_PRICE_BASES and o["currency"] == "EUR"]
    if len(listed) != len(found):
        bases = sorted({o["price_basis"] if o["price_basis"] is not None else "<missing>" for o in found})
        return None, "a price observation is not a gross EUR list price: " + ", ".join(bases)
    values = set()
    for o in listed:
        try:
            value = float(o["price_value"])
        except (TypeError, ValueError):
            return None, f"invalid price value {o['price_value']!r} for {market}"
        if not math.isfinite(value) or value <= 0:
            return None, f"invalid price value {o['price_value']!r} for {market}"
        values.add(value)
    if len(values) != 1:
        return None, f"competing {market} list prices {sorted(values)}"
    return float(values.pop()), f"{len(listed)} agreeing observation(s), bases {sorted({o['price_basis'] for o in listed})}"


def estimate_journey(chronos_root: Path, work: Path, candidate: dict, *, country: str, price_eur: float,
                     price_note: str = "", tariff: float | None = None) -> dict:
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
    return {"config_id": candidate["config_id"], "label": "USER_ASSUMPTION", "http": status, "inputs": payload,
            "input_receipt": {"supplied_by": "trial operator, copied from the inventory snapshot; NOT customer-supplied",
                              "own_weight": "inventory at_own_weight_kg, not statutory evidence",
                              "price": price_note},
            "body": body}


def _same_file(a: Path, b: Path) -> bool:
    """True when two paths name the same file: by identity (hard links, aliases) when
    both exist, otherwise by resolved absolute path (case-normalized on Windows)."""
    a, b = Path(a), Path(b)
    if a.exists() and b.exists():
        try:
            if os.path.samefile(a, b):
                return True
        except OSError:
            pass
    return os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve()))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chronos-root", required=True, type=Path)
    parser.add_argument("--inventory", type=Path, default=Path(__file__).resolve().parents[1] / "data/inventory/carautopsy.db")
    parser.add_argument("--out", type=Path, default=None, help="write the full JSON transcript here")
    args = parser.parse_args(argv)
    if args.out is not None and _same_file(args.out, args.inventory):
        raise SystemExit(f"--out must not overwrite the input inventory: {args.out} is the same file as {args.inventory}")
    evidence.verify_pin(args.chronos_root)
    tmp = tempfile.mkdtemp(prefix="trident-")
    try:
        work = Path(tmp)
        digest_before = hashlib.sha256(Path(args.inventory).read_bytes()).hexdigest()
        candidates = candidate_report(args.inventory)
        report = {"as_of": AS_OF.isoformat(), "chronos_head": evidence.CHRONOS_HEAD, "candidates": candidates}
        (work / "control").mkdir()
        report["synthetic_control"] = synthetic_control(args.chronos_root, work / "control")
        journeys = []
        for number, candidate in enumerate(candidates):
            if candidate["role"] in ("verified attempt + USER_ASSUMPTION", "USER_ASSUMPTION") or "control" in candidate["role"]:
                price, note = single_list_price(candidate)
                if price is None:
                    journeys.append({"config_id": candidate["config_id"], "market": candidate["market"], "refused": note})
                    continue
                (work / f"j{number}").mkdir()
                journeys.append(estimate_journey(args.chronos_root, work / f"j{number}", candidate,
                                                 country=candidate["market"], price_eur=price, price_note=note))
        report["user_assumption_journeys"] = journeys
        report["inventory_sha256"] = {"before": digest_before,
                                      "after": hashlib.sha256(Path(args.inventory).read_bytes()).hexdigest()}
    finally:
        rmtree(Path(tmp))
    failures = control_failures(report)
    if report["inventory_sha256"]["before"] != report["inventory_sha256"]["after"]:
        failures.append("inventory changed")
    if any(j.get("http") not in (200, None) for j in report["user_assumption_journeys"]):
        failures.append("user-assumption journey failed")
    report["failures"] = failures
    text = json.dumps(report, indent=2, sort_keys=True, default=str)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
