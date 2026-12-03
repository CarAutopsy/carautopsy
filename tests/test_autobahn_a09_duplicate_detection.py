"""Regression tests for duplicate detection without model_year_from (A09)."""

import copy
import json
from pathlib import Path

import pytest

from scripts.catalog_quality import (
    detect_duplicates,
    load_catalog,
    normalize_identity,
)

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas" / "vehicle-variant.schema.json"


def _records():
    return load_catalog(ROOT / "catalog" / "variants")


def _findings(records):
    identities = {
        str(record.get("variant_id") or path.stem): normalize_identity(record, str(record.get("variant_id") or path.stem))
        for path, record in records
    }
    return detect_duplicates(records, identities)


def test_eight_known_eea_duplicates_are_detected_without_model_year():
    findings = _findings(_records())
    probable = [item for item in findings if item["category"] == "PROBABLE_DUPLICATE"]
    aliases = set()
    for item in probable:
        aliases.update(part.strip() for part in item["message"].split("aliases", 1)[1].split(","))
    expected = {
        "eea-2887803-nissan-nissan", "eea-2887804-nissan-nissan",
        "eea-2887805-nissan-nissan", "eea-2887806-nissan-nissan",
        "eea-2887807-nissan-nissan", "eea-2888953-nissan-nissan",
        "eea-2888954-nissan-nissan", "eea-2888955-nissan-nissan",
        "eea-2888956-nissan-nissan",
    }
    assert expected.issubset(aliases), expected - aliases
    assert not any(item["category"] == "DUPLICATE_IDENTITY" for item in findings)


def test_confirmed_duplicate_still_uses_full_identity():
    first = {
        "variant_id": "a.one",
        "identity": {"make": "A", "model": "B", "variant_slug": "C", "model_year_from": 2020},
        "performance": {"power_w": 100000},
    }
    second = copy.deepcopy(first)
    second["variant_id"] = "a.two"
    findings = _findings([(Path("a.one.json"), first), (Path("a.two.json"), second)])
    categories = {item["category"] for item in findings}
    assert "DUPLICATE_IDENTITY" in categories


def test_sparse_identity_is_unresolved_not_silent():
    sparse = {"variant_id": "sparse.one", "identity": {"make": "Tesla", "model": "Model 3"}}
    findings = _findings([(Path("sparse.one.json"), sparse)])
    categories = {item["category"] for item in findings}
    assert "UNRESOLVED_IDENTITY" in categories
    assert "DUPLICATE_IDENTITY" not in categories
