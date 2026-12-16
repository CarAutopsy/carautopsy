"""Catalogue revision integrity tests (CLEAN SWEEP IX addendum A4)."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service  # noqa: E402


def _write_variants(tmp: Path, records: list[dict]) -> Path:
    vdir = tmp / "catalog" / "variants"
    vdir.mkdir(parents=True, exist_ok=True)
    for r in records:
        (vdir / (r["variant_id"] + ".json")).write_text(
            json.dumps(r, sort_keys=True), encoding="utf-8"
        )
    return tmp


def _sample() -> list[dict]:
    return [
        {
            "variant_id": "a.v1",
            "identity": {"make": "A", "model": "M", "model_year_from": 2025, "powertrain": "bev"},
            "offers": [{"country": "AT", "purchase_price_excl_vat_eur": 10000.0}],
            "performance": {"electric_motor_continuous_power_w": 50000},
            "provenance": {"confidence": "official"},
        },
        {
            "variant_id": "b.v2",
            "identity": {"make": "B", "model": "N", "model_year_from": 2026, "powertrain": "bev"},
            "offers": [{"country": "DE", "purchase_price_excl_vat_eur": 20000.0}],
            "performance": {"electric_motor_continuous_power_w": 60000},
            "provenance": {"confidence": "official"},
        },
    ]


def test_revision_changes_on_price_change() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        _write_variants(tmp, _sample())
        # point VARIANT_DIR
        old = engine_service.VARIANT_DIR
        engine_service.VARIANT_DIR = tmp / "catalog" / "variants"
        try:
            _, rev1, _ = engine_service._load_catalogue()
            # change price
            recs = _sample()
            recs[0]["offers"][0]["purchase_price_excl_vat_eur"] = 10001.0
            _write_variants(tmp, recs)
            _, rev2, _ = engine_service._load_catalogue()
            assert rev1 != rev2
        finally:
            engine_service.VARIANT_DIR = old


def test_revision_changes_on_weight_or_power_or_identity_or_provenance() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        old = engine_service.VARIANT_DIR
        engine_service.VARIANT_DIR = tmp / "catalog" / "variants"
        try:
            for mutate in ("weight", "power", "identity", "provenance"):
                _write_variants(tmp, _sample())
                _, base, _ = engine_service._load_catalogue()
                recs = _sample()
                if mutate == "weight":
                    recs[0].setdefault("dimensions", {})["own_weight_kg"] = 1500
                elif mutate == "power":
                    recs[0]["performance"]["electric_motor_continuous_power_w"] = 50001
                elif mutate == "identity":
                    recs[0]["identity"]["model"] = "M2"
                elif mutate == "provenance":
                    recs[0]["provenance"]["confidence"] = "approximate"
                _write_variants(tmp, recs)
                _, changed, _ = engine_service._load_catalogue()
                assert changed != base, mutate
        finally:
            engine_service.VARIANT_DIR = old


def test_revision_stable_under_whitespace_and_key_order() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        vdir = tmp / "catalog" / "variants"
        vdir.mkdir(parents=True, exist_ok=True)
        rec = _sample()[0]
        # write with different key order and whitespace
        (vdir / (rec["variant_id"] + ".json")).write_text(
            json.dumps(rec, indent=4, sort_keys=False), encoding="utf-8"
        )
        old = engine_service.VARIANT_DIR
        engine_service.VARIANT_DIR = vdir
        try:
            _, rev_pretty, _ = engine_service._load_catalogue()
            # compact sorted
            (vdir / (rec["variant_id"] + ".json")).write_text(
                json.dumps(rec, separators=(",", ":"), sort_keys=True), encoding="utf-8"
            )
            _, rev_compact, _ = engine_service._load_catalogue()
            assert rev_pretty == rev_compact
        finally:
            engine_service.VARIANT_DIR = old
