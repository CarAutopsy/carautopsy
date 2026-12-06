"""SOVEREIGN II acceptance tests (Task 6). Run on the VM (no Python on Windows)."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from sovereign_db_reconcile import resolve_input, calculate_with_contract, DataGapError  # noqa: E402
from tco_adapter import adapt_record  # noqa: E402


def _rec(vid):
    return json.loads((ROOT / "catalog/variants" / f"{vid}.json").read_text(encoding="utf-8"))


def test_nexus_counts_entries_not_files():
    r = json.loads((ROOT / "data/research/intake/NEXUS_INTAKE_REGISTER_20261205.json").read_text(encoding="utf-8"))
    items = r if isinstance(r, list) else r.get("items", r.get("register", []))
    assert isinstance(items, list) and len(items) >= 100, "NEXUS must count intake entries"


def test_first100_researched_vs_unattempted():
    led = json.loads((ROOT / "data/research/first100/first100_family_ledger_20261205_v3.json").read_text(encoding="utf-8"))
    counts = led.get("counts", {})
    assert counts.get("families_researched", 0) == 144 and counts.get("families_unattempted", 0) >= 0, counts
    assert counts.get("families_verified", 0) == 0, "ledger v3 must remain fail-closed"


def test_grand_ledger_and_foundry_inventoried():
    gl = subprocess.run(["git", "ls-tree", "-r", "--name-only", "origin/research/grand-ledger-274"],
                        cwd=ROOT, capture_output=True, text=True).stdout
    assert any("/candidates/" in f for f in gl.splitlines()), "GRAND LEDGER candidates must exist"
    assert Path("/home/architekt/wt-gemini-foundry-math-lab").exists(), "FOUNDRY worktree must exist"


def test_financial_research_observations_extracted():
    rep = json.loads((ROOT / "docs/sovereign/db-reconciliation-20261207.json").read_text(encoding="utf-8"))
    assert rep["corpora"]["FINANCIAL_RESEARCH"]["retained_tax_files"] >= 5
    assert len(rep["observations"]) > 100, "field-level observations must be extracted"


def test_duplicate_observations_reconciled():
    rep = json.loads((ROOT / "docs/sovereign/db-reconciliation-20261207.json").read_text(encoding="utf-8"))
    c = rep["corpora"]["MOTOR_ATLAS"]
    assert c["unique_configurations"] < c["records"] and c["duplicate_observations_reconciled"] > 0


def test_quarantined_excluded():
    rep = json.loads((ROOT / "docs/sovereign/db-reconciliation-20261207.json").read_text(encoding="utf-8"))
    ids = [o["variant_id"] for o in rep["observations"]]
    assert "tesla.model-3.highland.rwd-60" not in ids, "quarantined record must not appear"


def test_unapproved_cannot_enter_calculation():
    rec = _rec("renault.5.etech.52kwh-150")
    try:
        calculate_with_contract(rec, {}, {})
        raise AssertionError("calculation must be blocked by unapproved defaults (DATA_GAP)")
    except DataGapError:
        pass


def test_accepted_value_change_changes_engine_input():
    rec = json.loads(json.dumps(_rec("renault.5.etech.52kwh-150")))
    before = adapt_record(rec)["mapped_fields"]
    rec["dimensions"]["own_weight_kg"] = (rec["dimensions"]["own_weight_kg"] or 0) + 1
    after = adapt_record(rec)["mapped_fields"]
    assert before == after, "mapped path unchanged"
    r_before = resolve_input("dimensions.own_weight_kg", _rec("renault.5.etech.52kwh-150"), {})
    r_after = resolve_input("dimensions.own_weight_kg", rec, {})
    assert r_before["value"] != r_after["value"], "engine input must track the accepted database value"


def test_unknown_mandatory_blocks():
    rec = json.loads(json.dumps(_rec("renault.5.etech.52kwh-150")))
    rec["dimensions"]["own_weight_kg"] = None
    assert not adapt_record(rec)["accepted"], "unknown mandatory input must block acceptance"


def test_no_network_imports():
    src = (ROOT / "scripts/sovereign_db_reconcile.py").read_text(encoding="utf-8")
    for banned in ("urllib", "requests", "http.client", "socket", "curl", "fetch("):
        assert banned not in src, f"network access prohibited: {banned}"


def test_sov004_tesla_offer_fixture():
    from sovereign_db_reconcile import _dig_any
    found, v = _dig_any(_rec("tesla.model-y.hinterradantrieb.rwd"), "offers.0.list_price_minor")
    assert found is True and v == 3999000, (found, v)
    missing = _dig_any(_rec("tesla.model-y.hinterradantrieb.rwd"), "offers.9.list_price_minor")
    assert missing == (False, None), "invalid index must be structured missing"
    nullprobe = _dig_any({"a": {"b": None}}, "a.b")
    assert nullprobe == (True, None), "present null must be distinguished from missing"


def test_p01_tesla_offer_resolves():
    from sovereign_db_reconcile import _dig_any
    assert _dig_any(_rec("tesla.model-y.hinterradantrieb.rwd"), "offers.0.list_price_minor") == (True, 3999000)


def test_p02_negative_index_rejected():
    from sovereign_db_reconcile import _dig_any
    assert _dig_any(_rec("tesla.model-y.hinterradantrieb.rwd"), "offers.-1.list_price_minor")[0] is False


def test_p03_signed_index_rejected():
    from sovereign_db_reconcile import _dig_any
    assert _dig_any(_rec("tesla.model-y.hinterradantrieb.rwd"), "offers.+0.list_price_minor")[0] is False


def test_p04_leading_zero_index_rejected():
    from sovereign_db_reconcile import _dig_any
    assert _dig_any(_rec("tesla.model-y.hinterradantrieb.rwd"), "offers.00.list_price_minor")[0] is False


def test_p05_out_of_bounds_rejected():
    from sovereign_db_reconcile import _dig_any
    assert _dig_any(_rec("tesla.model-y.hinterradantrieb.rwd"), "offers.9.list_price_minor")[0] is False


def test_p06_null_vs_missing():
    from sovereign_db_reconcile import _dig_any
    assert _dig_any({"a": {"b": None}}, "a.b") == (True, None)
    assert _dig_any({"a": {}}, "a.b") == (False, None)


def test_p07_extract_gross_price():
    from sovereign_db_reconcile import extract_record_observations
    rec = _rec("tesla.model-y.hinterradantrieb.rwd")
    obs = {o["field"]: o for o in extract_record_observations(rec["variant_id"], rec, {}, {})}
    o = obs["offers.0.list_price_minor"]
    assert o["value"] == 3999000 and o.get("extraction") == "found", o


def test_p08_extract_net_price():
    from sovereign_db_reconcile import extract_record_observations
    rec = _rec("renault.5.etech.52kwh-150")
    obs = {o["field"]: o for o in extract_record_observations(rec["variant_id"], rec, {}, {})}
    o = obs["offers.0.purchase_price_excl_vat_eur"]
    assert o["value"] == rec["offers"][0]["purchase_price_excl_vat_eur"] and o["value"] is not None
    assert o.get("extraction") == "found"


def test_p09_unsupported_offer_field_rejected():
    from sovereign_db_reconcile import resolve_input
    r = resolve_input("offers.0.vat_basis", _rec("tesla.model-y.hinterradantrieb.rwd"), {})
    assert r["source_class"] == "UNSUPPORTED_FIELD", r


def test_p10_null_price_never_accepted():
    from sovereign_db_reconcile import resolve_input
    rec = _rec("tesla.model-y.hinterradantrieb.rwd")
    rec["offers"][0]["purchase_price_excl_vat_eur"] = None
    r = resolve_input("offers.0.purchase_price_excl_vat_eur", rec, {})
    assert r["source_class"] != "ACCEPTED_OBSERVATION", r


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("ALL SOVEREIGN ACCEPTANCE TESTS PASSED")
