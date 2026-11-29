import json
from pathlib import Path

import pytest

from scripts.staging_spec_input_adapter import AdapterError, generate


def _record(index: int) -> dict:
    return {
        "brand": "Test",
        "model": f"Model {index}",
        "variant": None,
        "model_year": None,
        "source_id": "none",
        "source_url": None,
        "source_date": None,
        "confidence": None,
    }


def test_skips_aggregate_snapshot_and_emits_candidates(tmp_path: Path) -> None:
    input_dir = tmp_path / "staging"
    input_dir.mkdir()

    for index in range(48):
        path = input_dir / f"{index:03d}-test.json"
        path.write_text(json.dumps(_record(index)), encoding="utf-8")

    aggregate = input_dir / "staging-candidates-snapshot.json"
    aggregate.write_text(json.dumps([_record(0)]), encoding="utf-8")

    result = generate(input_dir)

    assert result["observation_count"] == 48
    assert len(result["observations"]) == 48
    assert result["skipped_files"] == [
        {
            "path": str(aggregate),
            "reason": "aggregate_snapshot_not_individual_record",
            "read_only": True,
        }
    ]


def test_rejects_when_individual_record_count_is_wrong(tmp_path: Path) -> None:
    input_dir = tmp_path / "staging"
    input_dir.mkdir()

    for index in range(47):
        path = input_dir / f"{index:03d}-test.json"
        path.write_text(json.dumps(_record(index)), encoding="utf-8")

    with pytest.raises(AdapterError, match="COUNT_MISMATCH"):
        generate(input_dir)
