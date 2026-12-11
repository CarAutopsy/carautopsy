"""Regression test: DE HSN/TSN shard 0013 must not contain footer/header noise."""
from __future__ import annotations

import json
from pathlib import Path

SHARD = Path("data/research/rosetta/opencode/observations/de-hsn-tsn-0013.jsonl")


def test_shard_record_count():
    lines = [l for l in SHARD.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 2554, len(lines)


def test_no_header_footer_noise():
    for line in SHARD.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        oid = obj.get("observation_id", "")
        assert ":NA" not in oid, oid
        assert "zurück zum Inhaltsverzeichnis" not in oid
        assert "Kraftfahrt-Bundesamt" not in oid


def test_no_duplicate_observation_ids():
    ids = [json.loads(l)["observation_id"] for l in SHARD.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(ids) == len(set(ids))
