"""Regression tests: composer must never silently default technical fields.

Covers RWD, AWD, FWD and unknown drivetrain handling, plus the removed
silent defaults (body-style, measurement-source-url) per the ROADWORTHY III
checkpoint audit (F01/F02).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "roadworthy_compose_record.py"


def _evidence(tmp: Path, drive: str) -> Path:
    ev = {
        "schema_version": 1,
        "collected_utc": "2026-12-06T00:00:00Z",
        "primary_sources": [{"publisher": "t", "title": "t", "url": "https://example.org/pl", "retrieved_at": "2026-12-06", "rights": "research"}],
        "fields": {
            "identity.powertrain": {"value": "bev", "evidence_status": "verified"},
            "identity.vehicle_class": {"value": "M1", "evidence_status": "verified"},
            "performance.drive": {"value": drive, "source": "test: documented drivetrain", "note": "documented drivetrain", "evidence_status": "verified"},
            "performance.electric_motor_continuous_power_w": {"value": 55000, "evidence_status": "verified"},
            "dimensions.own_weight_kg": {"value": 1800, "evidence_status": "approximate"},
            "dimensions.max_permissible_mass_kg": {"value": 2300, "evidence_status": "verified"},
            "energy.consumption_wh_km.wltp_combined": {"value": 160, "evidence_status": "verified"},
            "energy.consumption_wh_km.real_world": {"value": 190, "evidence_status": "approximate"},
            "energy.battery_usable_wh": {"value": 60000, "evidence_status": "verified"},
            "energy.battery_gross_wh": {"value": 62700, "evidence_status": "verified"},
            "emissions.co2_wltp_gpkm": {"value": 0, "evidence_status": "verified"},
            "purchase_price_excl_vat_eur": {"value": 30000.0, "evidence_status": "verified", "vat_basis": "test"},
            "list_price_minor": {"value": 3600000, "evidence_status": "verified"},
            "warranty": {"vehicle_years": None, "vehicle_km": None, "battery_years": 8, "battery_km": 160000, "battery_soh_threshold_pct": 70},
        },
    }
    p = tmp / f"ev_{drive}.json"
    p.write_text(json.dumps(ev), encoding="utf-8")
    return p


def _base_cmd(tmp: Path, drive: str, out: Path) -> list:
    return [
        sys.executable, str(SCRIPT),
        "--evidence", str(_evidence(tmp, drive)),
        "--variant-id", f"test.vehicle.{out.stem}",
        "--make", "Test", "--make-slug", "test",
        "--model", "Vehicle", "--model-slug", "vehicle",
        "--generation", "I", "--generation-slug", "i",
        "--variant-name", "Trim", "--variant-slug", "trim",
        "--trim", "Trim", "--model-year-from", "2026",
        "--body-style", "hatchback",
        "--drive", drive,
        "--evidence-rel", "data/research/roadworthy/test_evidence.json",
        "--atlas-record", "test:record",
        "--price-source-url", "https://example.org/pl",
        "--price-date", "2026-12-06",
        "--price-license", "test licence",
        "--measurement-source-url", "https://example.org/test.pdf",
        "--out", str(out),
    ]


def test_drive_fwd_rwd_awd_unknown():
    tmp = Path(tempfile.mkdtemp())
    for drive in ("fwd", "rwd", "awd", "unknown"):
        out = tmp / f"rec_{drive}.json"
        proc = subprocess.run(_base_cmd(tmp, drive, out), capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        rec = json.loads(out.read_text(encoding="utf-8"))
        assert rec["performance"]["drive"] == drive, (drive, rec["performance"]["drive"])
        fp = rec["field_provenance"]["performance.drive"]
        assert fp["status"] == "verified"
        assert "documented" in fp["limitation"]


def test_missing_drive_arg_fails():
    tmp = Path(tempfile.mkdtemp())
    cmd = _base_cmd(tmp, "fwd", tmp / "rec_x.json")
    cmd.remove("--drive")
    cmd.remove("fwd")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode != 0, "composer must refuse to run without an explicit --drive"
    assert "--drive" in proc.stderr


def test_missing_body_style_fails():
    tmp = Path(tempfile.mkdtemp())
    cmd = _base_cmd(tmp, "rwd", tmp / "rec_y.json")
    cmd.remove("--body-style")
    cmd.remove("hatchback")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode != 0, "composer must refuse to run without an explicit --body-style"
    assert "--body-style" in proc.stderr


def test_missing_measurement_url_fails():
    tmp = Path(tempfile.mkdtemp())
    cmd = _base_cmd(tmp, "awd", tmp / "rec_z.json")
    idx = cmd.index("--measurement-source-url")
    del cmd[idx:idx + 2]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode != 0, "composer must refuse without --measurement-source-url (no fallback to the price URL)"
    assert "--measurement-source-url" in proc.stderr


def test_missing_battery_stays_unknown():
    tmp = Path(tempfile.mkdtemp())
    ev = {
        "schema_version": 1, "collected_utc": "2026-12-07T00:00:00Z",
        "primary_sources": [{"publisher": "t", "title": "t", "url": "https://example.org/pl", "retrieved_at": "2026-12-06", "rights": "research"}],
        "fields": {
            "identity.powertrain": {"value": "bev", "evidence_status": "verified"},
            "identity.vehicle_class": {"value": "M1", "evidence_status": "verified"},
            "performance.drive": {"value": "unknown", "source": "undocumented", "note": "not documented", "evidence_status": "approximate"},
            "performance.electric_motor_continuous_power_w": {"value": 55000, "evidence_status": "verified"},
            "dimensions.own_weight_kg": {"value": 1800, "evidence_status": "approximate"},
            "dimensions.max_permissible_mass_kg": {"value": 2300, "evidence_status": "verified"},
            "energy.consumption_wh_km.wltp_combined": {"value": 160, "evidence_status": "verified"},
            "energy.consumption_wh_km.real_world": {"value": 190, "evidence_status": "approximate"},
            "emissions.co2_wltp_gpkm": {"value": 0, "evidence_status": "verified"},
            "purchase_price_excl_vat_eur": {"value": 30000.0, "evidence_status": "verified", "vat_basis": "test"},
            "list_price_minor": {"value": 3600000, "evidence_status": "verified"},
            "warranty": {"vehicle_years": None, "vehicle_km": None, "battery_years": None, "battery_km": None, "battery_soh_threshold_pct": None},
        },
    }  # battery deliberately absent
    evp = tmp / "ev_nobatt.json"
    evp.write_text(json.dumps(ev), encoding="utf-8")
    out = tmp / "rec_nobatt.json"
    cmd = [
        sys.executable, str(SCRIPT), "--evidence", str(evp),
        "--variant-id", "test.vehicle.nobattery", "--make", "Test", "--make-slug", "test",
        "--model", "Vehicle", "--model-slug", "vehicle", "--generation", "I", "--generation-slug", "i",
        "--variant-name", "X", "--variant-slug", "x", "--trim", "T", "--model-year-from", "2026",
        "--body-style", "suv", "--drive", "unknown", "--evidence-rel", "data/research/roadworthy/test_evidence.json",
        "--atlas-record", "test:record", "--price-source-url", "https://example.org/pl",
        "--price-date", "2026-12-06", "--price-license", "test licence",
        "--measurement-source-url", "https://example.org/test.pdf", "--out", str(out),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["energy"]["battery_usable_wh"] is None, "missing battery must stay null, never zero"
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from tco_adapter import adapt_record
    r = adapt_record(rec)
    assert not r["accepted"] and "energy.battery_usable_wh" in r["missing_mandatory_inputs"], r
    assert rec["performance"]["drive"] == "unknown", "unknown drive must be carried, never defaulted"


if __name__ == "__main__":
    test_drive_fwd_rwd_awd_unknown()
    test_missing_drive_arg_fails()
    test_missing_body_style_fails()
    test_missing_measurement_url_fails()
    test_missing_battery_stays_unknown()
    print("ALL COMPOSER REGRESSION TESTS PASSED")
